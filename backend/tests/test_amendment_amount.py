# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The amount of a differential, before its merge (US-4940/L1, EP-45; WF-REV-0100-A).

The service gives the net gap of the re-estimated totals of a differential and of its base,
provision lines left out, signed, in total and by cost type: ``CostStructure.amount`` of a
differential not merged, the same amount at the report of its merge, null for any other structure
and for a merge refused. It is the gap the severity of a risk is (``own_estimate_gap``), by the same
rule, and the permission to read the grid suffices to read it. Every answer is validated against
the contract.
"""

from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

import pytest
from amendments_support import (
    OutOfDate,
    contributor_with,
    deleted,
    listed,
    node_labelled,
    on,
    open_amendment,
    opened_amendment,
)
from estimate_support import Costing, Lines, costing
from merges_support import client, merged, merging_worker, read_report
from nodes_support import put_facts, work_breakdown
from project_rows import base_row
from projects_support import Scene
from projects_support import scene as make_scene
from rebases_support import rebased
from risks_support import (
    MAKING,
    SEVERITY,
    STUDY,
    Costed,
    costed,
    declared,
    material,
    material_line,
)
from sqlalchemy import event, insert, select, update
from sqlalchemy.orm import Session

from waterfall.core.cost_settings.interface import (
    CostCategoryDraft,
    CostTypeDraft,
    create_cost_category,
    create_cost_type,
)
from waterfall.core.cost_settings.tables import CostType
from waterfall.core.estimate.interface import amendment_amounts, own_estimate_gap
from waterfall.core.revisions.interface import branch_base, mark_revision
from waterfall.core.revisions.tables import CostStructure
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now
from waterfall.platform.logs import logging_context

if TYPE_CHECKING:
    from collections.abc import Callable

    from nodes_support import Tree
    from openapi_core import OpenAPI
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database
    from waterfall.platform.keycloak import Keycloak
    from waterfall.platform.queue import TaskQueue
    from waterfall.platform.settings import ServiceSettings
    from waterfall.worker.runner import Worker

OPTION = "Option"


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories the lines name."""
    return costing(stage.database)


@pytest.fixture
def project(api: ContractClient, stage: Scene, costs: Costing) -> Costed:
    """Give the project costed at 1 000 in its current revision."""
    return costed(api, stage, costs)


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
    """Give a worker on the queue of the test that runs the merges."""
    return merging_worker(database, queue)


def amount_of(api: ContractClient, project: Costed, structure_id: str) -> Any:
    """Read the amount a structure carries in the list of the structures."""
    found = [each for each in listed(api, project) if each["structure_id"] == structure_id]
    assert len(found) == 1
    return found[0]["amount"]


def with_an_option(project: Costed, amount: str) -> None:
    """Add to the main structure a task of one line of material, which a differential may remove."""
    task = project.tree.made(OPTION)
    project.lines.made(task, **material(project.costs, "Câble", amount))


def adding(project: Costed, tree: Tree, label: str, *amounts: str) -> None:
    """Add a task to a differential, a line of material under it for each amount."""
    task = tree.made(label)
    for number, amount in enumerate(amounts):
        Lines(tree).made(task, **material(project.costs, f"{label} {number}", amount))


def total_by_type(amount: dict[str, Any]) -> list[tuple[str, str]]:
    """Give the labels and amounts of the cost types of an amount."""
    return [(each["label"], each["amount"]) for each in amount["by_cost_type"]]


@pytest.mark.story("US-4940")
@pytest.mark.requirement("WF-REV-0100-A")
def test_a_differential_just_created_has_a_nought_amount_and_the_main_structure_none(
    api: ContractClient, project: Costed
) -> None:
    # « Un différentiel qui vient d'être créé présente un montant nul. »
    structure_id = opened_amendment(api, project)
    assert amount_of(api, project, structure_id) == {"total": "0.00", "by_cost_type": []}
    main = next(each for each in listed(api, project) if each["kind"] == "main")
    assert main["amount"] is None
    # The answer to its creation carries it too.
    created = open_amendment(api, project, "Avenant 2")
    assert created.status_code == 201, created.text
    assert created.json()["amount"] == {"total": "0.00", "by_cost_type": []}


@pytest.mark.story("US-4940")
@pytest.mark.requirement("WF-REV-0100-A")
def test_a_differential_that_adds_two_lines_of_120_and_80_has_an_amount_of_200(
    api: ContractClient, project: Costed
) -> None:
    # « Un différentiel qui ajoute deux lignes de 120 et 80 présente un montant de 200. »
    tree = on(project.tree, opened_amendment(api, project))
    adding(project, tree, "Ajout", "120.00", "80.00")
    assert amount_of(api, project, tree.structure_id) == {
        "total": "200.00",
        "by_cost_type": [
            {
                "cost_type_id": amount_of(api, project, tree.structure_id)["by_cost_type"][0][
                    "cost_type_id"
                ],
                "label": "Matériel",
                "amount": "200.00",
            }
        ],
    }


@pytest.mark.story("US-4940")
@pytest.mark.requirement("WF-REV-0100-A")
def test_a_line_of_300_added_and_a_task_of_100_removed_give_an_amount_of_200(
    api: ContractClient, project: Costed
) -> None:
    # « Un différentiel qui ajoute une ligne de 300 et retire une tâche dont les lignes totalisent
    # 100 présente un montant de 200. »
    with_an_option(project, "100.00")
    tree = on(project.tree, opened_amendment(api, project))
    adding(project, tree, "Ajout", "300.00")
    deleted(tree, OPTION, project.stage.manager)
    assert amount_of(api, project, tree.structure_id)["total"] == "200.00"


@pytest.mark.story("US-4940")
@pytest.mark.requirement("WF-REV-0100-A")
def test_a_line_carried_from_100_to_130_gives_an_amount_of_30(
    api: ContractClient, project: Costed
) -> None:
    # « Un différentiel qui porte de 100 à 130 le montant réestimé d'une ligne existante présente
    # un montant de 30. »
    with_an_option(project, "100.00")
    tree = on(project.tree, opened_amendment(api, project))
    Lines(tree).changed(node_labelled(tree, "Câble"), unit_disbursement="130.00")
    assert amount_of(api, project, tree.structure_id)["total"] == "30.00"


@pytest.mark.story("US-4940")
def test_a_differential_that_removes_more_than_it_adds_has_a_negative_amount_signed(
    api: ContractClient, project: Costed
) -> None:
    with_an_option(project, "100.00")
    tree = on(project.tree, opened_amendment(api, project))
    adding(project, tree, "Ajout", "30.00")
    deleted(tree, OPTION, project.stage.manager)
    amount = amount_of(api, project, tree.structure_id)
    assert (amount["total"], total_by_type(amount)) == ("-70.00", [("Matériel", "-70.00")])


def a_type_and_its_category(database: Database, code: str, label: str) -> UUID:
    """Add a nature of cost and a category of it; give the category."""
    act = Act(None, utc_now())
    with database.transaction() as session:
        nature = create_cost_type(session, CostTypeDraft(code, label, "non_labor"), act)
        draft = CostCategoryDraft(f"{code}-001", label, f"607{len(code):03d}", nature.cost_type_id)
        return create_cost_category(session, draft, act).cost_category_id


@pytest.mark.story("US-4940")
def test_the_amount_is_given_by_cost_type_in_the_order_of_their_codes(
    api: ContractClient, project: Costed, database: Database
) -> None:
    # Three types, named by their labels: material "MAT" (50), labour (10 h at 65.00 = 650) and a
    # type of code "ZZZ" whose label sorts first, 20: the order of the codes is neither that of the
    # labels nor that of the amounts, ascending or descending.
    costs = project.costs
    last = a_type_and_its_category(database, "ZZZ", "Achats")
    tree = on(project.tree, opened_amendment(api, project))
    task = tree.made("Ajout")
    Lines(tree).made(task, **material(costs, "Câble", "50.00"))
    Lines(tree).made(task, label="Pose", quantity="1", resource_role_id=str(costs.role), hours="10")
    Lines(tree).made(
        task,
        label="Achat",
        quantity="1",
        cost_category_id=str(last),
        unit_disbursement="20.00",
    )
    amount = amount_of(api, project, tree.structure_id)
    assert amount["total"] == "720.00"
    with database.transaction() as session:
        codes = dict(
            session.execute(
                select(CostType.id, CostType.code).where(
                    CostType.id.in_([UUID(each["cost_type_id"]) for each in amount["by_cost_type"]])
                )
            ).all()
        )
    held = [
        (codes[UUID(each["cost_type_id"])], each["label"], each["amount"])
        for each in amount["by_cost_type"]
    ]
    by_code = sorted(held)
    assert held == by_code
    assert held != sorted(held, key=lambda each: each[1])
    assert held != sorted(held, key=lambda each: Decimal(each[2]))
    assert held != sorted(held, key=lambda each: Decimal(each[2]), reverse=True)
    assert held[-1] == ("ZZZ", "Achats", "20.00")
    assert dict(total_by_type(amount))["Matériel"] == "50.00"


@pytest.mark.story("US-4940")
def test_the_amount_counts_no_provision_line(api: ContractClient, project: Costed) -> None:
    # A line of a provision category the differential holds, written around the service, which
    # refuses it, is no part of its amount; the line of material beside it is.
    structure_id = opened_amendment(api, project)
    tree = on(project.tree, structure_id)
    task = tree.made("Ajout")
    adding(project, tree, "Matériel", "20.00")
    bearer = (project.project_id, project.revision_id, UUID(structure_id), UUID(task["node_id"]))
    with project.stage.owner.begin() as connection:
        material_line(connection, bearer, project.costs.provision, Decimal("500.00"))
    assert amount_of(api, project, structure_id)["total"] == "20.00"


@pytest.mark.story("US-4940")
def test_the_gap_of_an_own_estimate_counts_no_provision_line(project: Costed) -> None:
    # The severity of a risk leaves a line of a provision category of its own estimate out, as the
    # amount of a differential does: the own estimate, given a base, holds 200 and a provision
    # of 500.
    risk = declared(project)
    project_id, revision_id = project.project_id, project.revision_id
    base = base_row(project_id, revision_id)
    with project.stage.owner.begin() as connection:
        connection.execute(insert(CostStructure).values(**base))
        connection.execute(
            update(CostStructure)
            .where(CostStructure.id == risk.structure_id)
            .values(base_id=base["id"])
        )
        bearer = (project_id, revision_id, risk.structure_id, risk.task_id)
        material_line(connection, bearer, project.costs.provision, Decimal("500.00"))
    with project.stage.database.transaction() as session:
        assert own_estimate_gap(session, project_id, risk.structure_id) == SEVERITY


def mark(project: Costed) -> None:
    """Mark the revision of the project by the transaction of the worker."""
    with (
        logging_context(correlation_id="marking"),
        Session(project.stage.owner) as session,
        session.begin(),
    ):
        mark_revision(session, project.revision_id, "v1.0", None, Act(None, utc_now()))


@pytest.mark.story("US-4940")
def test_the_amount_of_a_marked_revision_reads_the_natures_it_kept_and_is_the_gap_of_a_risk(
    api: ContractClient, project: Costed, database: Database
) -> None:
    # The material type, a provision since the marking and renamed, is read on the image the
    # marking kept: its lines count, under the label they had; the severity says the same.
    tree = on(project.tree, opened_amendment(api, project))
    adding(project, tree, "Ajout", "120.00", "80.00")
    mark(project)
    with project.stage.owner.begin() as connection:
        connection.execute(
            update(CostType)
            .where(CostType.id.in_(select(CostType.id).where(CostType.code == "MAT")))
            .values(kind="provision", label="Aléas")
        )
    structure_id = UUID(tree.structure_id)
    with database.transaction() as session:
        gap = own_estimate_gap(session, project.project_id, structure_id)
        amount = amendment_amounts(
            session, project.project_id, project.revision_id, [structure_id]
        )[structure_id]
    assert [(each.label, each.amount) for each in amount.by_cost_type] == [
        ("Matériel", Decimal("200.00"))
    ]
    assert gap == amount.total == Decimal("200.00")


@pytest.mark.story("US-4940")
@pytest.mark.requirement("WF-REV-0100-A")
def test_the_amount_of_a_differential_out_of_date_is_read_against_its_base_until_its_update(
    api: ContractClient, project: Costed
) -> None:
    # « Le montant d'un différentiel à actualiser est celui de sa dernière mise à jour ou de sa
    # dernière saisie. »: the main structure moves on, the amount stays the last entry's; the
    # update brings the base to the main structure's, and the amount is read against it.
    with_an_option(project, "100.00")
    tree = on(project.tree, opened_amendment(api, project))
    adding(project, tree, "Ajout", "40.00")
    assert amount_of(api, project, tree.structure_id)["total"] == "40.00"
    Lines(project.tree).changed(node_labelled(project.tree, "Câble"), unit_disbursement="900.00")
    late = next(each for each in listed(api, project) if each["structure_id"] == tree.structure_id)
    assert late["is_up_to_date"] is False
    assert late["amount"]["total"] == "40.00"
    # The update takes the main structure's line over the differential's: its amount is still the
    # gap to its own, new, base.
    answer = rebased(api, OutOfDate(project, tree.structure_id, tree))
    assert answer.status_code == 200, answer.text
    assert answer.json()["amount"] == amount_of(api, project, tree.structure_id)
    assert answer.json()["amount"]["total"] == "40.00"
    # An entry after the update moves it: the amount is that of the last entry.
    adding(project, tree, "Suite", "10.00")
    assert amount_of(api, project, tree.structure_id)["total"] == "50.00"


@pytest.mark.story("US-4940")
@pytest.mark.requirement("WF-REV-0100-A")
def test_the_report_of_the_merge_presents_the_same_amount_and_none_when_it_is_refused(
    api: ContractClient, project: Costed
) -> None:
    # « Le compte rendu de sa fusion présente le même montant. »
    with_an_option(project, "100.00")
    tree = on(project.tree, opened_amendment(api, project))
    adding(project, tree, "Ajout", "300.00")
    deleted(tree, OPTION, project.stage.manager)
    report = read_report(api, project, tree.structure_id)
    assert report["refusals"] == []
    assert report["amount"] == amount_of(api, project, tree.structure_id)
    assert report["amount"]["total"] == "200.00"
    # A merge refused gives no amount: the differential takes an order item out of its work package.
    stage = project.stage
    package, item = work_breakdown(stage)
    study = str(project.tasks[STUDY])
    post = project.tree.made("Câblage", parent_id=study)
    put_facts(stage, study, work_package_id=package)
    put_facts(stage, post["node_id"], order_item_id=item)
    other = on(project.tree, opened_amendment(api, project, "Avenant 2"))
    adding(project, other, "Ajout", "10.00")
    held = {each["structure_id"]: each["lock_version"] for each in listed(api, project)}
    sent = {
        "node_ids": [node_labelled(other, "Câblage")["node_id"]],
        "parent_id": node_labelled(other, MAKING)["node_id"],
        "lock_version": held[other.structure_id],
    }
    moved = api.post(f"{other.path}/nodes/move", headers=stage.manager.headers, json=sent)
    assert moved.status_code == 200, moved.text
    refused = read_report(api, project, other.structure_id)
    assert refused["refusals"]
    assert refused["amount"] is None


@pytest.mark.story("US-4940")
def test_a_differential_merged_has_no_amount_any_more_and_nor_has_the_main_structure(
    api: ContractClient, project: Costed, worker: Worker
) -> None:
    tree = on(project.tree, opened_amendment(api, project))
    adding(project, tree, "Ajout", "120.00")
    assert amount_of(api, project, tree.structure_id)["total"] == "120.00"
    task = merged(api, project, worker, tree.structure_id)
    assert task["status"] == "succeeded", task
    held = {each["structure_id"]: each for each in listed(api, project)}
    assert held[tree.structure_id]["is_merged"] is True
    assert held[tree.structure_id]["amount"] is None
    assert [each["amount"] for each in held.values() if each["kind"] == "main"] == [None]


@pytest.mark.story("US-4940")
def test_the_permission_to_read_the_grid_suffices_to_read_the_amount(
    api: ContractClient, project: Costed, realm: TestRealm
) -> None:
    tree = on(project.tree, opened_amendment(api, project))
    adding(project, tree, "Ajout", "120.00", "80.00")
    reader = contributor_with(project, realm)
    read = [each for each in listed(api, project, reader) if each["kind"] == "amendment"]
    assert [each["amount"]["total"] for each in read] == ["200.00"]


@pytest.mark.story("US-4940")
def test_the_amount_is_the_gap_a_risk_severity_is_by_the_same_function(
    api: ContractClient, project: Costed, database: Database
) -> None:
    tree = on(project.tree, opened_amendment(api, project))
    adding(project, tree, "Ajout", "120.00", "80.00")
    with database.transaction() as session:
        structure_id = UUID(tree.structure_id)
        gap = own_estimate_gap(session, project.project_id, structure_id)
        amounts = amendment_amounts(
            session, project.project_id, project.revision_id, [structure_id]
        )
        assert branch_base(session, project.project_id, structure_id) is not None
    assert gap == amounts[structure_id].total
    assert str(gap) == "200.00"


@pytest.mark.story("US-4940")
def test_the_statements_the_amounts_cost_do_not_grow_with_the_number_of_differentials(
    api: ContractClient, project: Costed, database: Database
) -> None:
    # The reading of the structures is the banner of every screen: the amounts of every
    # differential are read at once, a constant number of statements whatever their number.
    first = on(project.tree, opened_amendment(api, project, "Avenant 1"))
    adding(project, first, "Ajout", "120.00", "80.00", "10.00")

    def count_statements(call: Callable[[], object]) -> int:
        counted: list[str] = []

        def count(*arguments: Any) -> None:
            counted.append(str(arguments[2]))

        event.listen(database.engine, "before_cursor_execute", count)
        try:
            call()
        finally:
            event.remove(database.engine, "before_cursor_execute", count)
        return len(counted)

    def statements(asked: list[UUID]) -> int:
        def read() -> None:
            with database.transaction() as session:
                amendment_amounts(session, project.project_id, project.revision_id, asked)

        return count_statements(read)

    one = statements([UUID(first.structure_id)])
    listing_one = count_statements(lambda: listed(api, project))
    second = on(project.tree, opened_amendment(api, project, "Avenant 2"))
    adding(project, second, "Autre", "5.00", "6.00")
    third = on(project.tree, opened_amendment(api, project, "Avenant 3"))
    asked = [UUID(each.structure_id) for each in (first, second, third)]
    assert statements(asked) == one
    # The route of the list: the two more differentials add no statement but their own listing's.
    assert count_statements(lambda: listed(api, project)) - listing_one <= 2
