# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Rows copied from a grid of the project, pasted whole in inserting (US-3990/L1).

The request names the rows copied — the revision, the structure, the nodes (``PastePreview.source``)
—, and the service copies the nodes, not their text (WF-IHM-0180; EP-31, decision 8): tasks,
subordinates, lines and the links between them, as new nodes of a lineage of their own, not
started, without attachment to the work breakdown, placed under the active row. The plan keeps the
identifiers; the preview and the confirmation read the source, the confirmation judging again.
Every answer is checked against the contract, on the main structure of the current revision of a
project its manager made (``nodes_support``), its categories rated (``estimate_support``).
"""

from datetime import timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import paste_support
import pytest
from amendments_support import on, opened_amendment
from estimate_support import Costing, Lines, costing
from history_support import counter, delete, link, plans, put_column, redone, undone
from nodes_support import (
    Tree,
    instant,
    mark,
    opened,
    put_facts,
    refusal,
    set_progress,
    signed_in,
)
from nodes_support import work_breakdown as breakdown
from opening_support import opened_revision
from paste_support import apply
from planning_support import DAY
from projects_support import create, designate
from risks_support import costed, declared
from sqlalchemy import delete as deleted
from sqlalchemy import select
from sqlalchemy import update as updated

from waterfall.core.cost_settings.tables import CostCategory
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.tables import Node
from waterfall.core.resource_settings.tables import ResourceRole
from waterfall.core.revisions.tables import CostStructure

if TYPE_CHECKING:
    from projects_support import Person, Scene
    from realm import TestRealm
    from support import ContractClient

stage, tree, who = paste_support.stage, paste_support.tree, paste_support.who
# The columns each grid shows, with their headers in French: the text of rows copied, which a
# paste in inserting does not read.
SHOWN = {
    "planning": [{"column": "label", "header": "Nom"}, {"column": "duration", "header": "Durée"}],
    "estimate": [
        {"column": "label", "header": "Libellé"},
        {"column": "quantity", "header": "Quantité"},
    ],
}
NOTHING_DROPPED = {"links": 0, "provision_lines": 0}


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines of the scene name, rated for the year."""
    return costing(stage.database)


@pytest.fixture
def lines(tree: Tree) -> Lines:
    """Give the lines of the main structure."""
    return Lines(tree)


def source_of(tree: Tree, *nodes: dict[str, Any] | UUID) -> dict[str, Any]:
    """Give the rows copied from the grid of a structure: its revision, itself, the nodes."""
    return {
        "revision_id": tree.revision["revision_id"],
        "structure_id": tree.structure_id,
        "node_ids": [str(each if isinstance(each, UUID) else each["node_id"]) for each in nodes],
    }


def copying(
    tree: Tree,
    target: dict[str, Any] | str,
    source: dict[str, Any],
    grid: str = "planning",
    who: Person | None = None,
) -> Any:
    """Preview rows copied from a grid pasted in inserting on a row; give the answer.

    The rows carry the text of the copy under its headers, as the clipboard does, which only the
    replacing reads.
    """
    shown = SHOWN[grid]
    rows = [[each["header"] for each in shown], *(["Texte", "1"] for _ in source["node_ids"])]
    sent = {
        "mode": "insert",
        "grid": grid,
        "language": "fr",
        "shown_columns": shown,
        "target_rows": [],
        "source": source,
        "target_node_id": target if isinstance(target, str) else target["node_id"],
        "target_column": "label",
        "rows": rows,
    }
    headers = (who or tree.stage.manager).headers
    return tree.api.post(f"{tree.path}/nodes/paste-preview", headers=headers, json=sent)


def copied(
    tree: Tree,
    target: dict[str, Any] | str,
    source: dict[str, Any],
    grid: str = "planning",
    who: Person | None = None,
) -> dict[str, Any]:
    """Preview rows copied that must be previewed; give the plan."""
    answer = copying(tree, target, source, grid, who)
    assert answer.status_code == 200, answer.text
    return answer.json()


def confirmed(tree: Tree, plan: dict[str, Any], who: Person | None = None) -> dict[str, Any]:
    """Confirm a plan that must be confirmed; give what is answered."""
    answer = apply(tree, plan, who)
    assert answer.status_code == 200, answer.text
    return answer.json()


def reasons(plan: dict[str, Any]) -> list[tuple[int, str | None, str]]:
    """Give the refusals of a plan: the row, the column if there is one, the code."""
    return [(each["row"], each.get("column"), each["code"]) for each in plan["rejected"]]


def label_of(item: dict[str, Any]) -> str:
    """Give the label of a node read: its task's, or its line's."""
    return item["task"]["label"] if item["kind"] == "task" else item["estimate_line"]["label"]


def outline(tree: Tree) -> list[str]:
    """Read the labels of the nodes of the structure in the order of the plan, lines included."""
    return [label_of(each) for each in tree.items()]


def made_since(tree: Tree, before: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Give the nodes the structure holds that it did not, by label."""
    known = {each["node_id"] for each in before}
    return {label_of(each): each for each in tree.items() if each["node_id"] not in known}


def budgeted(stage: Scene, line: dict[str, Any]) -> Decimal | None:
    """Read the budgeted amount a line keeps, which its reading completes by its re-estimate."""
    with stage.database.transaction() as session:
        return session.scalar(
            select(EstimateLine.budgeted_amount).where(
                EstimateLine.node_id == UUID(line["node_id"])
            )
        )


def material(costs: Costing, label: str, **line: Any) -> dict[str, Any]:
    """Give a line of material, of one unit at 350.00."""
    held = {"quantity": "1", "cost_category_id": str(costs.material), "unit_disbursement": "350.00"}
    return {**held, "label": label, **line}


def labour(costs: Costing, label: str) -> dict[str, Any]:
    """Give a line of labour of the role of the scene: two engineers for ten hours."""
    return {"label": label, "resource_role_id": str(costs.role), "quantity": "2", "hours": "10"}


# --- The two sentences of the Vérif --------------------------------------------------------------


@pytest.mark.requirement("WF-IHM-0180-A")
def test_two_linked_tasks_copied_then_pasted_in_inserting_give_two_new_tasks_linked_together(
    tree: Tree, stage: Scene
) -> None:
    # Vérif : « Deux tâches liées copiées puis collées en insérant donnent deux tâches nouvelles
    # liées entre elles, sous la ligne active. »
    study = tree.made("Étude")
    works = tree.made("Travaux")
    assert link(tree, works, stage.manager, study).status_code == 200
    reception = tree.made("Réception")
    before = tree.items()
    plan = copied(tree, reception, source_of(tree, study, works))
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (2, 2, [])
    assert (plan["headers"], plan["columns"], plan["ignored_dates"]) == (False, [], 0)
    assert plan["dropped"] == NOTHING_DROPPED
    assert tree.items() == before
    confirmed(tree, plan)
    assert tree.labels() == ["Étude", "Travaux", "Réception", "Étude", "Travaux"]
    made = made_since(tree, before)
    [given] = made["Travaux"]["predecessors"]
    assert given["predecessor_node_id"] == made["Étude"]["node_id"]
    # The originals keep their own link, and the copies are new nodes of a lineage of their own.
    [kept] = tree.node(works["node_id"])["predecessors"]
    assert kept["predecessor_node_id"] == study["node_id"]
    for each in made.values():
        assert each["lineage_id"] == each["node_id"]
        assert each["parent_id"] is None


@pytest.mark.requirement("WF-IHM-0180-A")
def test_a_task_copied_with_a_subordinate_and_two_lines_gives_a_task_bearing_them_anew(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # Vérif : « Une tâche copiée avec une subordonnée et deux lignes de devis, collée en insérant,
    # donne une tâche nouvelle qui porte une subordonnée et deux lignes. » — copied from the
    # planning, which does not show the lines: the task carries them all the same.
    study = tree.made("Étude")
    surveys = tree.made("Relevés", parent_id=study["node_id"])
    lines.made(study, **material(costs, "Câble"))
    lines.made(study, **labour(costs, "Conception"))
    works = tree.made("Travaux")
    before = tree.items()
    plan = copied(tree, works, source_of(tree, study))
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (1, 4, [])
    body = confirmed(tree, plan)
    assert outline(tree) == [
        "Étude",
        "Câble",
        "Conception",
        "Relevés",
        "Travaux",
        "Étude",
        "Câble",
        "Conception",
        "Relevés",
    ]
    made = made_since(tree, before)
    bearer = made["Étude"]["node_id"]
    assert [made[label]["parent_id"] for label in ("Relevés", "Câble", "Conception")] == [
        bearer,
        bearer,
        bearer,
    ]
    assert made["Relevés"]["node_id"] != surveys["node_id"]
    # The answer names every node created, as a write of the structure does.
    assert {each["node_id"] for each in body["nodes"]} == {
        each["node_id"] for each in made.values()
    }


# --- What a copy keeps and loses -----------------------------------------------------------------


@pytest.mark.story("US-3990")
def test_a_copy_keeps_what_was_entered_and_nothing_of_the_execution_nor_of_the_attachment(
    tree: Tree, stage: Scene, lines: Lines, costs: Costing
) -> None:
    # « Les copies sont des tâches et des lignes nouvelles, de lignée nouvelle, non démarrées et
    # sans rattachement au lotissement ; elles gardent leurs valeurs saisies [...] et ni
    # avancement, ni reste réestimé. Leur montant budgété suit la règle d'une ligne créée. »
    finish = DAY + timedelta(days=2)
    manual = {
        "scheduling_mode": "manual",
        "description": "Amont",
        "start": {"date": DAY.isoformat()},
        "finish": {"date": finish.isoformat()},
    }
    study = tree.made("Étude", task=manual)
    lines.made(study, **material(costs, "Câble", payment_delay_days=30))
    lines.made(study, **labour(costs, "Conception"))
    package, _ = breakdown(stage)
    put_facts(stage, study["node_id"], work_package_id=package, external_id="12")
    set_progress(stage, study["node_id"], "started", DAY)
    works = tree.made("Travaux")
    before = tree.items()
    confirmed(tree, copied(tree, works, source_of(tree, study)))
    made = made_since(tree, before)
    task, original = made["Étude"]["task"], tree.node(study["node_id"])["task"]
    for name in ("description", "scheduling_mode", "duration", "start", "finish"):
        assert task[name] == original[name], name
    assert (task["progress"], task["started_on"]) == ("not_started", None)
    assert (task["work_package_id"], task["order_item_id"], task["external_id"]) == (
        None,
        None,
        None,
    )
    cable, design = made["Câble"]["estimate_line"], made["Conception"]["estimate_line"]
    assert (cable["cost_category_id"], Decimal(cable["quantity"])) == (str(costs.material), 1)
    assert Decimal(cable["unit_disbursement"]) == Decimal(350)
    assert cable["payment_delay_days"] == 30
    assert design["resource_role_id"] == str(costs.role)
    assert (Decimal(design["quantity"]), Decimal(design["hours"])) == (2, 10)
    # A project without a reference revision: the budgeted amount of a line created is null, read
    # as its re-estimated amount (``budgeted_of``).
    assert Decimal(cable["reestimated_amount"]) == Decimal(350)
    assert budgeted(stage, made["Câble"]) is None


@pytest.mark.story("US-3990")
def test_a_subordinate_named_with_its_summary_is_copied_once(tree: Tree) -> None:
    # « Une subordonnée sélectionnée avec sa récapitulative n'est copiée qu'une fois. »
    study = tree.made("Étude")
    surveys = tree.made("Relevés", parent_id=study["node_id"])
    plan = copied(tree, surveys, source_of(tree, study, surveys))
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (1, 2, [])
    confirmed(tree, plan)
    assert tree.labels() == ["Étude", "Relevés", "Étude", "Relevés"]


# --- The links -----------------------------------------------------------------------------------


@pytest.mark.story("US-3990")
def test_the_links_that_leave_the_copy_are_dropped_and_counted(tree: Tree, stage: Scene) -> None:
    # « Les liaisons entre tâches copiées sont recréées entre leurs copies ; celles qui sortent du
    # bloc sont abandonnées, et l'aperçu en dit le nombre. »
    study = tree.made("Étude")
    works = tree.made("Travaux")
    reception = tree.made("Réception")
    assert link(tree, works, stage.manager, study).status_code == 200
    assert link(tree, reception, stage.manager, tree.node(works["node_id"])).status_code == 200
    alone = copied(tree, reception, source_of(tree, works))
    assert alone["dropped"] == {"links": 2, "provision_lines": 0}
    plan = copied(tree, reception, source_of(tree, works, reception))
    assert plan["dropped"] == {"links": 1, "provision_lines": 0}
    before = tree.items()
    confirmed(tree, plan)
    made = made_since(tree, before)
    assert made["Travaux"]["predecessors"] == []
    [given] = made["Réception"]["predecessors"]
    assert given["predecessor_node_id"] == made["Travaux"]["node_id"]


@pytest.mark.story("US-3990")
def test_a_provision_line_of_a_risk_is_not_copied_and_the_preview_says_so(
    api: ContractClient, stage: Scene, costs: Costing
) -> None:
    # « Une ligne de provision d'un risque (WF-RIS-0010) n'est pas copiée, et l'aperçu le dit. »
    project = costed(api, stage, costs)
    risk = declared(project)
    held = project.tree
    study = tree_node(held, project.tasks["Étude"])
    plan = copied(held, study, source_of(held, study))
    assert plan["dropped"] == {"links": 0, "provision_lines": 1}
    assert (plan["accepted"], plan["created"]) == (1, 2)
    alone = copied(held, study, source_of(held, risk.provision_node_id), "estimate")
    assert (alone["accepted"], alone["created"], alone["rejected"]) == (0, 0, [])
    assert alone["dropped"] == {"links": 0, "provision_lines": 1}
    before = held.items()
    confirmed(held, plan)
    assert set(made_since(held, before)) == {"Étude", "Plans"}


def tree_node(tree: Tree, node_id: UUID) -> dict[str, Any]:
    """Read a node of a structure by its identifier."""
    return tree.node(str(node_id))


# --- The place -----------------------------------------------------------------------------------


@pytest.mark.story("US-3990")
def test_the_tasks_go_after_the_active_task_and_its_subordinates_and_move_the_next(
    tree: Tree,
) -> None:
    # « Les tâches collées deviennent sœurs de la tâche active, après elle et ses subordonnées. »
    study = tree.made("Étude")
    tree.made("Relevés", parent_id=study["node_id"])
    works = tree.made("Travaux")
    before = tree.items()
    body = confirmed(tree, copied(tree, study, source_of(tree, works)))
    assert tree.labels() == ["Étude", "Relevés", "Travaux", "Travaux"]
    made = made_since(tree, before)
    assert made["Travaux"]["parent_id"] is None
    # The original « Travaux », moved down a rank, is named with the copy.
    assert {each["node_id"] for each in body["nodes"]} == {
        made["Travaux"]["node_id"],
        works["node_id"],
    }


@pytest.mark.story("US-3990")
def test_on_a_line_the_tasks_go_after_its_task_and_the_lines_alone_after_it(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # « [...] sur une ligne de devis, sœurs de la tâche qui la porte. Des lignes de devis copiées
    # seules se placent à la fin des lignes de la tâche active, ou juste après la ligne active. »
    study = tree.made("Étude")
    cable = lines.made(study, **material(costs, "Câble"))["nodes"][0]
    lines.made(study, **material(costs, "Gaine"))
    works = tree.made("Travaux")
    beam = lines.made(works, **material(costs, "Poutre"))["nodes"][0]
    confirmed(tree, copied(tree, cable, source_of(tree, beam), "estimate"))
    assert outline(tree) == ["Étude", "Câble", "Poutre", "Gaine", "Travaux", "Poutre"]
    confirmed(tree, copied(tree, cable, source_of(tree, works), "estimate"))
    assert outline(tree) == [
        "Étude",
        "Câble",
        "Poutre",
        "Gaine",
        "Travaux",
        "Poutre",
        "Travaux",
        "Poutre",
    ]
    confirmed(tree, copied(tree, works, source_of(tree, cable), "estimate"))
    assert outline(tree)[-3:] == ["Travaux", "Poutre", "Câble"]


@pytest.mark.story("US-3990")
def test_lines_copied_alone_are_refused_in_the_planning_which_does_not_show_them(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # « [...] collées dans le planning, qui ne les montre pas, elles sont refusées en le disant. »
    study = tree.made("Étude")
    cable = lines.made(study, **material(costs, "Câble"))["nodes"][0]
    works = tree.made("Travaux")
    plan = copied(tree, works, source_of(tree, cable, works))
    assert reasons(plan) == [(0, None, "PASTE_KIND_NOT_SHOWN")]
    assert (plan["accepted"], plan["created"]) == (1, 1)


@pytest.mark.story("US-3990")
def test_lines_copied_alone_under_a_completed_task_are_refused_as_their_creation(
    tree: Tree, stage: Scene, lines: Lines, costs: Costing
) -> None:
    study = tree.made("Étude")
    cable = lines.made(study, **material(costs, "Câble"))["nodes"][0]
    works = tree.made("Travaux")
    set_progress(stage, works["node_id"], "completed", DAY)
    plan = copied(tree, works, source_of(tree, cable), "estimate")
    assert reasons(plan) == [(0, None, "STATE_FORBIDS_OPERATION")]
    assert plan["rejected"][0]["params"] == {"missing_condition": "task_not_completed"}
    assert (plan["accepted"], plan["created"]) == (0, 0)


# --- The source ----------------------------------------------------------------------------------


@pytest.mark.story("US-3990")
def test_rows_copied_from_a_marked_revision_are_pasted_into_the_current_one(
    api: ContractClient, tree: Tree, stage: Scene
) -> None:
    # « La source est une grille du même projet : n'importe laquelle de ses révisions, marquée
    # comprise [...] ; la cible est une structure de la révision en cours. »
    study = tree.made("Étude")
    mark(stage, tree.revision)
    current = Tree(api, stage, opened(api, stage))
    [kept] = current.items()
    before = current.items()
    confirmed(current, copied(current, kept, source_of(tree, study)))
    made = made_since(current, before)
    assert current.labels() == ["Étude", "Étude"]
    assert made["Étude"]["lineage_id"] not in {study["lineage_id"], kept["lineage_id"]}


@pytest.mark.story("US-3990")
def test_rows_copied_from_the_own_estimate_of_a_risk_are_pasted_into_the_main_structure(
    api: ContractClient, stage: Scene, costs: Costing
) -> None:
    # [...] et de ses structures — principale, différentielle, devis propre d'un risque.
    project = costed(api, stage, costs)
    risk = declared(project, "Étude de sol")
    held = project.tree
    source = {
        "revision_id": str(project.revision_id),
        "structure_id": str(risk.structure_id),
        "node_ids": [str(risk.task_id)],
    }
    works = tree_node(held, project.tasks["Réalisation"])
    before = held.items()
    plan = copied(held, works, source)
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (1, 2, [])
    confirmed(held, plan)
    made = made_since(held, before)
    assert made["Étude de sol"]["kind"] == "task"
    assert made["Étude de sol"]["origin_risk_id"] is None
    assert [each["kind"] for each in made.values()] == ["task", "estimate_line"]


@pytest.mark.story("US-3990")
def test_rows_copied_from_another_project_are_refused_and_nothing_is_kept(
    api: ContractClient, tree: Tree, stage: Scene
) -> None:
    # « Des lignes copiées d'un autre projet sont refusées en le disant. »
    study = tree.made("Étude")
    other = create(api, stage.manager, label="Autre projet")
    path = f"/api/v1/projects/{other['project_id']}/revisions"
    revision = opened_revision(api, path, stage.manager.headers)
    structures = api.get(
        f"{path}/{revision['revision_id']}/structures", headers=stage.manager.headers
    ).json()
    foreign = {
        "revision_id": revision["revision_id"],
        "structure_id": structures[0]["structure_id"],
        "node_ids": [study["node_id"]],
    }
    answer = copying(tree, study, foreign)
    assert refusal(answer) == (422, "PASTE_SOURCE_UNKNOWN", {})
    # A structure of the project named with another revision is none of it either.
    mixed = {**source_of(tree, study), "revision_id": revision["revision_id"]}
    assert refusal(copying(tree, study, mixed)) == (422, "PASTE_SOURCE_UNKNOWN", {})
    assert plans(stage) == []


@pytest.mark.story("US-3990")
def test_a_node_the_source_no_longer_holds_refuses_its_row(tree: Tree, stage: Scene) -> None:
    # « Le collage lit la source au moment où il colle, non à la copie : des lignes supprimées
    # entre-temps sont refusées en le disant. »
    study = tree.made("Étude")
    gone = tree.made("Abandonnée")
    assert delete(tree, gone, stage.manager).status_code == 200
    plan = copied(tree, study, source_of(tree, gone, study, uuid4()))
    assert reasons(plan) == [(0, None, "PASTE_SOURCE_UNKNOWN"), (2, None, "PASTE_SOURCE_UNKNOWN")]
    assert (plan["accepted"], plan["created"]) == (1, 1)


@pytest.mark.story("US-3990")
def test_the_confirmation_reads_the_source_again(
    api: ContractClient, stage: Scene, costs: Costing
) -> None:
    # The plan keeps the identifiers, not the content: a task of the own estimate deleted between
    # the preview and the confirmation is refused then, and nothing is written.
    project = costed(api, stage, costs)
    risk = declared(project, "Étude de sol")
    held = project.tree
    source = {
        "revision_id": str(project.revision_id),
        "structure_id": str(risk.structure_id),
        "node_ids": [str(risk.task_id)],
    }
    works = tree_node(held, project.tasks["Réalisation"])
    plan = copied(held, works, source)
    with stage.owner.begin() as connection:
        connection.execute(deleted(Node).where(Node.id == risk.task_id))
    before = (counter(held), held.items())
    body = confirmed(held, plan)
    assert [(each["row"], each["code"]) for each in body["rejected"]] == [
        (0, "PASTE_SOURCE_UNKNOWN")
    ]
    assert body["nodes"] == []
    assert (counter(held), held.items()) == before


# --- The refusals --------------------------------------------------------------------------------


@pytest.mark.story("US-3990")
def test_a_role_deactivated_since_refuses_its_line_not_its_task(
    tree: Tree, stage: Scene, lines: Lines, costs: Costing
) -> None:
    # « [...] un rôle ou une catégorie désactivés depuis refusent leur ligne, non sa tâche. »
    study = tree.made("Étude")
    lines.made(study, **material(costs, "Câble"))
    lines.made(study, **labour(costs, "Conception"))
    works = tree.made("Travaux")
    put_column(stage, ResourceRole, costs.role, is_active=False)
    plan = copied(tree, works, source_of(tree, study))
    assert reasons(plan) == [(0, "resource_role", "INACTIVE_REFERENCE_OBJECT")]
    assert (plan["accepted"], plan["created"]) == (1, 2)
    before = tree.items()
    confirmed(tree, plan)
    assert sorted(made_since(tree, before)) == ["Câble", "Étude"]


@pytest.mark.story("US-3990")
def test_the_confirmation_judges_again_a_category_deactivated_since_the_preview(
    tree: Tree, stage: Scene, lines: Lines, costs: Costing
) -> None:
    study = tree.made("Étude")
    lines.made(study, **material(costs, "Câble"))
    works = tree.made("Travaux")
    plan = copied(tree, works, source_of(tree, study), "estimate")
    assert (plan["created"], plan["rejected"]) == (2, [])
    put_column(stage, CostCategory, costs.material, is_active=False)
    before = tree.items()
    body = confirmed(tree, plan)
    assert [(each["row"], each["column"], each["code"]) for each in body["rejected"]] == [
        (0, "cost_category", "INACTIVE_REFERENCE_OBJECT")
    ]
    assert sorted(made_since(tree, before)) == ["Étude"]


@pytest.mark.story("US-3990")
@pytest.mark.usefixtures("costs")
def test_whoever_writes_the_estimate_alone_copies_lines_but_no_task(
    tree: Tree, stage: Scene, lines: Lines, costs: Costing, realm: TestRealm
) -> None:
    # « Créer des tâches depuis la grille du devis demande planning.write, comme le collage livré
    # (#2775). »
    reads = ("planning.read", "estimate.read", "remaining.read")
    estimating = signed_in(stage, realm, permissions=(*reads, "estimate.write"))
    study = tree.made("Étude")
    cable = lines.made(study, **material(costs, "Câble"))["nodes"][0]
    refused = copying(tree, study, source_of(tree, study), "estimate", estimating)
    assert refusal(refused) == (403, "PERMISSION_MISSING", {"missing_permission": "planning.write"})
    plan = copied(tree, study, source_of(tree, cable), "estimate", estimating)
    confirmed(tree, plan, estimating)
    assert outline(tree) == ["Étude", "Câble", "Câble"]


# --- The history ---------------------------------------------------------------------------------


@pytest.mark.story("US-5760")
@pytest.mark.usefixtures("refusing_rows_without_revision")
@pytest.mark.story("US-3990")
def test_a_copy_is_one_entry_undone_and_redone_whole_with_its_links(
    tree: Tree, who: Person, lines: Lines, costs: Costing
) -> None:
    # « Confirmé, le collage est une seule écriture et une seule entrée de l'historique. »
    study = tree.made("Étude")
    works = tree.made("Travaux")
    assert link(tree, works, tree.stage.manager, study).status_code == 200
    lines.made(works, **material(costs, "Poutre"))
    before = tree.items()
    confirmed(tree, copied(tree, works, source_of(tree, study, works), who=who), who)
    assert len(made_since(tree, before)) == 3
    undone(tree, who)
    assert tree.items() == before
    redone(tree, who)
    made = made_since(tree, before)
    assert sorted(made) == ["Poutre", "Travaux", "Étude"]
    [given] = made["Travaux"]["predecessors"]
    assert given["predecessor_node_id"] == made["Étude"]["node_id"]
    assert made["Poutre"]["parent_id"] == made["Travaux"]["node_id"]


@pytest.mark.story("US-3990")
def test_a_line_copied_on_a_project_with_a_reference_is_budgeted_nought(
    api: ContractClient, tree: Tree, stage: Scene, costs: Costing
) -> None:
    # « Leur montant budgété suit la règle d'une ligne créée » : nought, the reference holding none
    # of its lineage (US-2240), whatever the line copied was budgeted.
    Lines(tree).made(tree.made("Étude"), **material(costs, "Câble"))
    mark(stage, tree.revision)
    designate(api, stage, tree.revision)
    current = Tree(api, stage, opened(api, stage))
    study = current.made("Travaux")
    Lines(current).made(study, **material(costs, "Poutre"))
    before = current.items()
    confirmed(current, copied(current, study, source_of(current, study)))
    made = made_since(current, before)
    assert budgeted(stage, made["Poutre"]) == 0


# --- The refusals the preview and the confirmation tell -------------------------------------------


def amended(api: ContractClient, project: Any) -> Tree:
    """Open a differential on the project costed and give its tree."""
    return on(project.tree, opened_amendment(api, project))


def labelled(tree: Tree, label: str) -> dict[str, Any]:
    """Read the node of a structure that bears a label."""
    [found] = [each for each in tree.items() if label_of(each) == label]
    return found


@pytest.mark.story("US-3990")
def test_a_copy_beyond_the_horizon_of_the_project_is_refused_naming_the_row_of_its_task(
    api: ContractClient, tree: Tree, stage: Scene
) -> None:
    # #3624 : la confirmation refuse le collage entier et nomme la tâche créée, par son libellé,
    # son nœud nul et la ligne qui la copie. A manual task far from the start of its revision fits
    # in fifteen years; copied into a revision that starts earlier, its copy does not.
    far = DAY + timedelta(days=5400)
    sent = {"scheduling_mode": "manual", "start": instant(far, "0"), "finish": instant(far, "8")}
    lointaine = tree.made("Lointaine", task=sent)
    mark(stage, tree.revision)
    current = Tree(api, stage, opened(api, stage))
    [kept] = current.items()
    assert delete(current, kept, stage.manager).status_code == 200
    anchor = current.made("Ancre")
    with stage.owner.begin() as connection:
        connection.execute(
            updated(CostStructure)
            .where(CostStructure.id == UUID(current.structure_id))
            .values(planning_start_on=DAY - timedelta(weeks=20))
        )
    plan = copied(current, anchor, source_of(tree, lointaine))
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (1, 1, [])
    before = (counter(current), current.items())
    answer = apply(current, plan)
    assert refusal(answer) == (
        422,
        "PROJECT_HORIZON_EXCEEDED",
        {"task": {"node_id": None, "label": "Lointaine", "row": 0}},
    )
    assert (counter(current), current.items()) == before


@pytest.mark.story("US-3990")
def test_a_target_a_differential_removes_refuses_the_whole_copy_at_the_row_0(
    api: ContractClient, stage: Scene, costs: Costing
) -> None:
    # « Une cible retirée par un différentiel » : one refusal, the row 0, the column of the
    # active cell; confirmed, the plan writes nothing and states the refusal again.
    project = costed(api, stage, costs)
    held = amended(api, project)
    removed = labelled(held, "Fabrication")
    assert delete(held, removed, stage.manager).status_code == 200
    removed = labelled(held, "Fabrication")
    assert removed["difference"] == "removed"
    study = tree_node(project.tree, project.tasks["Étude"])
    plan = copied(held, removed, source_of(project.tree, study), "estimate")
    assert reasons(plan) == [(0, "label", "PASTE_TARGET_REMOVED")]
    assert (plan["accepted"], plan["created"]) == (0, 0)
    before = (counter(held), held.items())
    body = confirmed(held, plan)
    assert [(each["row"], each["code"]) for each in body["rejected"]] == [
        (0, "PASTE_TARGET_REMOVED")
    ]
    assert body["nodes"] == []
    assert (counter(held), held.items()) == before


@pytest.mark.story("US-3990")
def test_a_copy_judged_on_a_structure_another_writer_changed_is_stale(
    tree: Tree, stage: Scene
) -> None:
    # Un écrivain passe entre l'aperçu et la confirmation : le plan est périmé (412), rien n'est
    # écrit.
    study = tree.made("Étude")
    works = tree.made("Travaux")
    plan = copied(tree, works, source_of(tree, study))
    assert tree.change(tree.node(works["node_id"]), None, description="Repris").status_code == 200
    before = tree.items()
    assert refusal(apply(tree, plan))[:2] == (412, "STALE_LOCK_VERSION")
    assert tree.items() == before
    assert plans(stage) != []


@pytest.mark.story("US-3990")
def test_a_block_pasted_into_its_own_structure_on_a_row_of_the_block_is_placed_after_it(
    tree: Tree,
) -> None:
    # The active task is one of the rows copied: the source is the structure written, read once.
    study = tree.made("Étude")
    tree.made("Relevés", parent_id=study["node_id"])
    works = tree.made("Travaux")
    tree.made("Réception")
    before = tree.items()
    plan = copied(tree, works, source_of(tree, study, works))
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (2, 3, [])
    confirmed(tree, plan)
    assert tree.labels() == [
        "Étude",
        "Relevés",
        "Travaux",
        "Étude",
        "Relevés",
        "Travaux",
        "Réception",
    ]
    made = made_since(tree, before)
    assert made["Relevés"]["parent_id"] == made["Étude"]["node_id"]
    assert [each["row_number"] for each in tree.items()] == list(range(1, 8))


@pytest.mark.story("US-3990")
def test_rows_copied_from_a_differential_are_pasted_into_the_main_structure(
    api: ContractClient, stage: Scene, costs: Costing
) -> None:
    # La source est une structure différentielle : the task it adds and the one it inherits.
    project = costed(api, stage, costs)
    held = amended(api, project)
    tests = held.made("Essais")
    Lines(held).made(tests, **material(costs, "Banc d'essai", unit_disbursement="50.00"))
    main = project.tree
    works = tree_node(main, project.tasks["Réalisation"])
    before = main.items()
    plan = copied(main, works, source_of(held, tests, labelled(held, "Étude")))
    assert (plan["accepted"], plan["rejected"]) == (2, [])
    confirmed(main, plan)
    made = made_since(main, before)
    assert {"Essais", "Banc d'essai", "Étude", "Plans"} <= set(made)
    assert made["Banc d'essai"]["parent_id"] == made["Essais"]["node_id"]


@pytest.mark.story("US-3990")
def test_a_node_named_twice_and_unknown_to_the_source_is_refused_once(tree: Tree) -> None:
    # « nommé deux fois, copié une fois » : the duplicate of an unknown node is no refusal.
    study = tree.made("Étude")
    gone = uuid4()
    plan = copied(tree, study, source_of(tree, study, gone, gone, study))
    assert reasons(plan) == [(1, None, "PASTE_SOURCE_UNKNOWN")]
    assert (plan["accepted"], plan["created"]) == (1, 1)


@pytest.mark.story("US-3990")
def test_lines_copied_alone_all_refused_leave_the_active_task_unredated(
    tree: Tree, stage: Scene, lines: Lines, costs: Costing
) -> None:
    # No line accepted, the active task is no bearer: nothing is written, nothing is replayed.
    study = tree.made("Étude")
    cable = lines.made(study, **material(costs, "Câble"))["nodes"][0]
    works = tree.made("Travaux")
    put_column(stage, CostCategory, costs.material, is_active=False)
    plan = copied(tree, works, source_of(tree, cable), "estimate")
    assert (plan["accepted"], plan["created"]) == (0, 0)
    before = (counter(tree), tree.items())
    body = confirmed(tree, plan)
    assert body["nodes"] == []
    assert (counter(tree), tree.items()) == before
