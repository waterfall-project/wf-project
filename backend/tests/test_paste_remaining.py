# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A block pasted in the grid of the remaining to commit (US-4010/L1).

Under ``grid: remaining``, the figures of a line are its re-estimated remaining: a row on a line
re-estimates it by the rules and the refusals of ``setLineRemaining``, the line marked; a row that
creates a line creates it as the « Insérer une ligne » of the grid does, not anticipated, its
budgeted amount nought (WF-RAE-0050). The headers of the export « Reste à engager » are known,
« Jours restants » read in days at the hours of a day of the installation (WF-INTF-0120); the
budget and the previous remaining are computed, set aside and named. The paste asks for
``remaining.write``, at its preview as at its confirmation. On the main structure of the current
revision of a project In progress, its reference written through the service
(``remaining_support``); every answer is checked against the contract.
"""

from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

import pytest
from access_rows import role
from estimate_support import Costing, Lines, costing
from history_support import counter, redo, redone, undo, undone
from nodes_support import Tree, refusal, signed_in
from paste_support import applied, apply, block, planned
from projects_support import put_in_state
from projects_support import scene as make_scene
from remaining_support import Review, in_progress, line_named
from risks_support import Costed, Risks
from sqlalchemy import delete, insert, select

from waterfall.core.access_roles.tables import UserAccessRole
from waterfall.core.estimate.tables import EstimateLine

if TYPE_CHECKING:
    from projects_support import Person, Scene
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.platform.database import Database

BASIS = "reestimated_amount_basis"
JUNE_THIRD = "2026-06-03"
READS = ("planning.read", "estimate.read", "remaining.read")
REMAINING_MISSING = (403, "PERMISSION_MISSING", {"missing_permission": "remaining.write"})
# The columns the grid of the remaining to commit shows, in its order, with their headers.
COLUMNS = [
    {"column": "label", "header": "Libellé"},
    {"column": "budgeted_amount", "header": "Budget"},
    {"column": "previous_quantity", "header": "Quantité précédente"},
    {"column": "previous_hours", "header": "Heures précédentes"},
    {"column": "previous_reestimated_amount", "header": "Reste précédent"},
    {"column": "quantity", "header": "Quantité"},
    {"column": "hours", "header": "Heures"},
    {"column": "unit_disbursement", "header": "Débours unitaire"},
]
REMAINING: dict[str, Any] = {"grid": "remaining", "shown_columns": COLUMNS}
INSERTING: dict[str, Any] = {**REMAINING, "mode": "insert", "target_rows": []}


@pytest.fixture
def stage(api: ContractClient, owner: Engine, database: Database, realm: TestRealm) -> Scene:
    """Give a platform, its sessions, and the project its manager made."""
    return make_scene(api, owner, database, realm)


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines name, rated 65.00 for the year."""
    return costing(stage.database)


@pytest.fixture
def review(api: ContractClient, stage: Scene, costs: Costing) -> Review:
    """Give the project In progress, its tasks and their lines.

    The wiring, its supplies at 100 and its labour at 100 hours; the tests and their bench at 50.
    """

    def build(tree: Tree, lines: Lines) -> None:
        wiring = tree.made("Câblage")
        lines.made(wiring, **_material(costs, "Fournitures", "100"))
        lines.made(wiring, label="Raccordement", quantity="1", hours="100", **_role(costs))
        tests = tree.made("Essais")
        lines.made(tests, **_material(costs, "Banc", "50"))

    return in_progress(api, stage, build)


def _material(costs: Costing, label: str, amount: str) -> dict[str, Any]:
    """Give a line of material: one at the amount said."""
    return {
        "label": label,
        "quantity": "1",
        "cost_category_id": str(costs.material),
        "unit_disbursement": amount,
    }


def _role(costs: Costing) -> dict[str, str]:
    """Give the role of the scene, which makes a line of labour."""
    return {"resource_role_id": str(costs.role)}


def _facet(tree: Tree, label: str) -> dict[str, Any]:
    """Read the facet of the line of a label."""
    return line_named(tree, label)["estimate_line"]


def _marked(stage: Scene, line: dict[str, Any]) -> bool:
    """Tell whether a line carries the mark of a re-estimation."""
    with stage.database.transaction() as session:
        found = session.scalar(
            select(EstimateLine.reestimated_at).where(EstimateLine.node_id == UUID(line["node_id"]))
        )
    return found is not None


def _complete(tree: Tree, label: str) -> None:
    """Complete the task of a line, its only one, by setting its remaining to nought."""
    line = line_named(tree, label)
    sent = {"lock_version": line["lock_version"], BASIS: {"quantity": "0"}}
    sent["completed_on"] = JUNE_THIRD
    path = f"{tree.path}/nodes/{line['node_id']}/remaining"
    answer = tree.api.put(path, headers=tree.stage.manager.headers, json=sent)
    assert answer.status_code == 200, answer.text


def _regrant(stage: Scene, who: Person, *permissions: str) -> None:
    """Give a contributor a role of ``permissions`` and the three readings in place of its own."""
    held = role(stage.database, f"Rôle {uuid4().hex}", permissions=(*READS, *permissions))
    with stage.database.transaction() as session:
        session.execute(delete(UserAccessRole).where(UserAccessRole.user_account_id == who.user_id))
        session.execute(
            insert(UserAccessRole).values(user_account_id=who.user_id, access_role_id=held)
        )


# --- Replacing: the remaining re-estimated, by the rules of ``setLineRemaining`` ---------------


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_block_pasted_in_replacing_re_estimates_the_lines_shown_and_marks_them(
    review: Review, stage: Scene
) -> None:
    # « Un bloc collé en remplaçant qui tient dans les lignes sous la ligne active écrit leurs
    # valeurs, et n'en crée aucune ; s'il dépasse la dernière ligne, il crée une ligne pour chaque
    # ligne en trop » : dans la grille du reste à engager, les restes réestimés des lignes
    # montrées, par les règles de leur saisie (``setLineRemaining``) — le budget laissé, la ligne
    # marquée réestimée.
    tree = review.tree
    supplies = line_named(tree, "Fournitures")
    plan = planned(tree, supplies, "quantity", [["2"], ["3"]], **REMAINING)
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (2, 0, [])
    applied(tree, plan)
    wired, labour = _facet(tree, "Fournitures"), _facet(tree, "Raccordement")
    assert (wired["quantity"], wired["budgeted_amount"], wired["reestimated_amount"]) == (
        "2",
        "100.00",
        "200.00",
    )
    assert (labour["quantity"], labour["budgeted_amount"], labour["reestimated_amount"]) == (
        "3",
        "6500.00",
        "19500.00",
    )
    assert _marked(stage, line_named(tree, "Fournitures"))
    assert _marked(stage, line_named(tree, "Raccordement"))
    assert not _marked(stage, line_named(tree, "Banc"))


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_row_re_estimates_the_figures_alone_and_skips_a_cell_that_says_what_the_line_holds(
    review: Review,
) -> None:
    # « par les règles et les refus de leur saisie (``setLineRemaining``) » : une saisie du reste
    # n'écrit que les grandeurs ; un libellé changé est refusé (FIELD_NOT_ACCEPTED), un libellé
    # inchangé, recollé depuis la grille, est sauté, et une grandeur négative refusée comme à la
    # saisie. Une ligne dont toutes les cellules disent ce qu'elle porte n'écrit rien.
    tree = review.tree
    supplies = line_named(tree, "Fournitures")
    before = counter(tree)
    plan = planned(tree, supplies, "label", [["Câbles", "", "", "", "", "2"]], **REMAINING)
    assert plan["accepted"] == 0
    assert [(each["column"], each["code"]) for each in plan["rejected"]] == [
        ("label", "FIELD_NOT_ACCEPTED")
    ]
    plan = planned(tree, supplies, "quantity", [["-1"]], **REMAINING)
    assert [(each["column"], each["code"]) for each in plan["rejected"]] == [
        ("quantity", "VALUE_OUT_OF_RANGE")
    ]
    same = planned(tree, supplies, "label", [["Fournitures", "100", "", "", "", "1"]], **REMAINING)
    assert (same["accepted"], same["rejected"]) == (0, [])
    plan = planned(tree, supplies, "label", [["Fournitures", "", "", "", "", "4"]], **REMAINING)
    assert (plan["accepted"], plan["rejected"]) == (1, [])
    applied(tree, plan)
    assert _facet(tree, "Fournitures")["quantity"] == "4"
    assert counter(tree) == before + 1


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_line_of_a_completed_task_or_of_a_project_not_in_progress_is_refused_with_its_condition(
    review: Review, stage: Scene
) -> None:
    # Les refus de ``setLineRemaining`` : la ligne d'une tâche terminée (``task_not_completed``),
    # puis la phase du projet (``project_in_progress``), chaque cellule refusée par sa colonne.
    tree = review.tree
    _complete(tree, "Banc")
    bench = line_named(tree, "Banc")
    plan = planned(tree, bench, "quantity", [["2"]], **REMAINING)
    assert [(each["code"], each["params"]) for each in plan["rejected"]] == [
        ("STATE_FORBIDS_OPERATION", {"missing_condition": "task_not_completed"})
    ]
    put_in_state(stage.owner, stage.project["project_id"], "pricing")
    supplies = line_named(tree, "Fournitures")
    plan = planned(tree, supplies, "quantity", [["2"]], **REMAINING)
    assert [(each["column"], each["code"], each["params"]) for each in plan["rejected"]] == [
        ("quantity", "STATE_FORBIDS_OPERATION", {"missing_condition": "project_in_progress"})
    ]
    unchanged = planned(tree, supplies, "quantity", [["1"]], **REMAINING)
    assert (unchanged["accepted"], unchanged["rejected"]) == (0, [])


def _task_of(tree: Tree, label: str) -> dict[str, Any]:
    """Read the task that bears the line of a label."""
    parent = line_named(tree, label)["parent_id"]
    return next(item for item in tree.items() if item["node_id"] == parent)


def _refused(plan: dict[str, Any]) -> list[tuple[int, str | None, str, dict[str, Any]]]:
    """Give the refusals of a plan: the row, the column if any, the code and its parameters."""
    return [
        (each["row"], each.get("column"), each["code"], each.get("params", {}))
        for each in plan["rejected"]
    ]


@pytest.mark.story("US-4010")
def test_a_paste_never_completes_a_task_and_refuses_the_row_that_would_leave_it_no_remaining(
    review: Review,
) -> None:
    # Hors périmètre d'US-4010 : « Terminer une tâche par un collage qui met ses restes à zéro :
    # c'est l'import du reste à engager et le Kanban. » Par « les règles et les refus de leur saisie
    # (``setLineRemaining``) », la ligne qui laisserait sa tâche sans reste est refusée comme cette
    # saisie sans date (COMPLETION_DATE_REQUIRED, la tâche nommée), à l'aperçu et à la
    # confirmation, et n'est pas écrite. Deux lignes d'une même tâche mises à zéro dans un bloc : la
    # première passe, la seconde, qui fermerait la tâche, est refusée. The block runs over the rows
    # shown, the task of the tests among them, which its empty cell leaves as it is.
    tree = review.tree
    supplies = line_named(tree, "Fournitures")
    wiring, tests = _task_of(tree, "Fournitures"), _task_of(tree, "Banc")
    plan = planned(tree, supplies, "quantity", [["0"], ["0"], [""], ["0"]], **REMAINING)
    closing = [
        (1, "quantity", "COMPLETION_DATE_REQUIRED", {"task_node_id": wiring["node_id"]}),
        (3, "quantity", "COMPLETION_DATE_REQUIRED", {"task_node_id": tests["node_id"]}),
    ]
    assert (plan["accepted"], _refused(plan)) == (1, closing)
    assert _refused(applied(tree, plan)) == closing
    assert _facet(tree, "Fournitures")["reestimated_amount"] == "0.00"
    assert _facet(tree, "Raccordement")["reestimated_amount"] == "6500.00"
    assert _facet(tree, "Banc")["reestimated_amount"] == "50.00"
    assert {_task_of(tree, label)["task"]["progress"] for label in ("Raccordement", "Banc")} == {
        "not_started"
    }


@pytest.mark.story("US-4010")
def test_a_line_the_block_creates_does_not_keep_the_task_open_for_the_line_set_to_nought(
    review: Review,
) -> None:
    # Borne le refus d'un collage qui terminerait la tâche (#5914) : une ligne que le bloc crée
    # sous la même tâche ne la garde pas ouverte, car seules les lignes existantes comptent. En
    # remplaçant, la dernière ligne ouverte de la tâche des essais remise à zéro est refusée en
    # COMPLETION_DATE_REQUIRED, la tâche nommée, alors que la ligne neuve, sous la même tâche,
    # la laisserait ouverte : le refus reste du côté sûr, rien n'est écrit pour cette cellule.
    tree = review.tree
    bench = line_named(tree, "Banc")
    tests = _task_of(tree, "Banc")
    rows = [
        ["Rôle ou catégorie", "Désignation", "Débours restant"],
        ["", "Banc", "0"],
        ["Matériel électrique (606001)", "Recette", "300"],
    ]
    plan = planned(tree, bench, "label", rows, **REMAINING)
    named = {"task_node_id": tests["node_id"]}
    closing = [
        (1, column, "COMPLETION_DATE_REQUIRED", named) for column in ("label", "unit_disbursement")
    ]
    assert (plan["created"], _refused(plan)) == (1, closing)
    assert _refused(applied(tree, plan)) == closing
    assert _task_of(tree, "Recette")["node_id"] == tests["node_id"]
    assert _facet(tree, "Recette")["reestimated_amount"] == "300.00"
    assert _facet(tree, "Banc")["reestimated_amount"] == "50.00"
    assert _task_of(tree, "Banc")["task"]["progress"] == "not_started"


@pytest.mark.story("US-4010")
def test_a_line_set_to_nought_beside_a_line_that_keeps_a_remaining_is_written(
    review: Review,
) -> None:
    # The labour of the wiring keeps its remaining: the supplies set to nought leave the task open,
    # written as ``setLineRemaining`` writes them, without a date.
    tree = review.tree
    supplies = line_named(tree, "Fournitures")
    plan = planned(tree, supplies, "quantity", [["0"]], **REMAINING)
    assert (plan["accepted"], plan["rejected"]) == (1, [])
    assert applied(tree, plan)["rejected"] == []
    assert _facet(tree, "Fournitures")["reestimated_amount"] == "0.00"
    assert _task_of(tree, "Fournitures")["task"]["progress"] == "not_started"


@pytest.mark.story("US-4010")
def test_a_block_whose_cells_all_say_what_the_lines_hold_is_confirmed_without_writing(
    review: Review,
) -> None:
    # Every row judged again finds nothing to write: the confirmation writes nothing, refuses
    # nothing, and leaves the counter of the structure as it was.
    tree = review.tree
    supplies = line_named(tree, "Fournitures")
    plan = planned(tree, supplies, "quantity", [["1"], ["1"]], **REMAINING)
    assert (plan["accepted"], plan["rejected"]) == (0, [])
    before = (counter(tree), tree.items())
    answer = applied(tree, plan)
    assert (answer["nodes"], answer["rejected"]) == ([], [])
    assert (counter(tree), tree.items()) == before


@pytest.mark.story("US-4010")
def test_a_provision_line_is_refused_when_its_cell_changes_and_skipped_when_it_says_the_same(
    api: ContractClient, review: Review, stage: Scene, costs: Costing
) -> None:
    # « par les règles et les refus de leur saisie (``setLineRemaining``) » : la ligne de provision
    # d'un risque n'est pas réestimée (``line_not_provision``), chaque cellule refusée par sa
    # colonne ; une cellule qui dit ce qu'elle porte est sautée, sans refus.
    tree = review.tree
    wiring = _task_of(tree, "Fournitures")
    project = Costed(
        stage,
        costs,
        tree,
        review.lines,
        UUID(stage.project["project_id"]),
        UUID(tree.revision["revision_id"]),
        UUID(tree.structure_id),
        {"Câblage": UUID(wiring["node_id"])},
    )
    risk = Risks(api, project).declared_costed(provision_task_id=wiring["node_id"])
    line = tree.node(risk["provision_node_id"])
    held = line["estimate_line"]["quantity"]
    plan = planned(tree, line, "quantity", [[str(Decimal(held) + 1)]], **REMAINING)
    named = {"missing_condition": "line_not_provision"}
    assert (plan["accepted"], _refused(plan)) == (
        0,
        [(0, "quantity", "STATE_FORBIDS_OPERATION", named)],
    )
    same = planned(tree, line, "quantity", [[held.replace(".", ",")]], **REMAINING)
    assert (same["accepted"], same["rejected"]) == (0, [])
    assert tree.node(risk["provision_node_id"])["estimate_line"] == line["estimate_line"]


# --- The columns: computed set aside, the headers of the export -------------------------------


@pytest.mark.story("US-4010")
def test_the_budget_and_the_previous_remaining_are_set_aside_and_named_with_headers_or_without(
    review: Review,
) -> None:
    # « Les colonnes du budget et de la revue précédente, calculées, sont ignorées et nommées à
    # l'aperçu. »
    tree = review.tree
    supplies = line_named(tree, "Fournitures")
    rows = [["999", "7", "8", "9", "2"]]
    plan = planned(tree, supplies, "budgeted_amount", rows, **REMAINING)
    assert plan["columns"] == [
        {"column": "budgeted_amount", "ignored": "computed"},
        {"column": "previous_quantity", "ignored": "computed"},
        {"column": "previous_hours", "ignored": "computed"},
        {"column": "previous_reestimated_amount", "ignored": "computed"},
        {"column": "quantity"},
    ]
    assert (plan["accepted"], plan["rejected"]) == (1, [])
    headed = [["Quantité", "Budget", "Reste précédent"], ["3", "1", "2"]]
    plan = planned(tree, supplies, "label", headed, **REMAINING)
    assert plan["headers"] is True
    assert plan["columns"] == [
        {"column": "quantity", "header": "Quantité"},
        {"column": "budgeted_amount", "header": "Budget", "ignored": "computed"},
        {
            "column": "previous_reestimated_amount",
            "header": "Reste précédent",
            "ignored": "computed",
        },
    ]
    applied(tree, plan)
    wired = _facet(tree, "Fournitures")
    assert (wired["quantity"], wired["budgeted_amount"]) == ("3", "100.00")


@pytest.mark.requirement("WF-INTF-0120-A")
def test_the_headers_of_the_export_are_known_and_three_days_give_twenty_four_hours(
    review: Review,
) -> None:
    # « Les en-têtes de l'export « Reste à engager » (annexe B) sont reconnus : « Jours restants »
    # se lit en jours, à la constante d'heures par jour de l'installation — avec huit heures par
    # jour, trois jours collés donnent un reste de vingt-quatre heures (WF-INTF-0120) —, « Débours
    # restant » en montant. »
    tree = review.tree
    supplies = line_named(tree, "Fournitures")
    rows = [
        ["Désignation", "Budget", "Jours restants", "Débours restant", "Main-d’œuvre", "ID ligne"],
        ["Fournitures", "100", "", "250", "", "x"],
        ["Raccordement", "6500", "3", "", "", "y"],
    ]
    plan = planned(tree, supplies, "label", rows, **REMAINING)
    assert plan["columns"] == [
        {"column": "label", "header": "Désignation"},
        {"column": "budgeted_amount", "header": "Budget", "ignored": "computed"},
        {"column": "hours", "header": "Jours restants"},
        {"column": "unit_disbursement", "header": "Débours restant"},
        {"header": "Main-d’œuvre", "ignored": "computed"},
        {"header": "ID ligne", "ignored": "not_carried"},
    ]
    assert (plan["accepted"], plan["rejected"]) == (2, [])
    applied(tree, plan)
    labour = _facet(tree, "Raccordement")
    assert (Decimal(labour["quantity"]), Decimal(labour["hours"])) == (1, 24)
    assert labour["reestimated_amount"] == "1560.00"
    wired = _facet(tree, "Fournitures")
    assert (wired["unit_disbursement"], wired["reestimated_amount"]) == ("250.00", "250.00")


@pytest.mark.story("US-4660")
@pytest.mark.requirement("WF-INTF-0120-A")
@pytest.mark.parametrize(
    ("budget", "previous"),
    [
        ("Montant budgété", "Réestimé à la revue précédente"),
        ("Budget", "Reste précédent"),  # the headers of the exports before US-4660
    ],
)
def test_the_headers_of_the_export_are_known_under_their_new_and_their_former_names(
    review: Review, budget: str, previous: str
) -> None:
    tree = review.tree
    supplies = line_named(tree, "Fournitures")
    rows = [["Désignation", budget, previous, "Reste à engager"], ["Fournitures", "100", "2", "3"]]
    plan = planned(tree, supplies, "label", rows, **REMAINING)
    assert plan["columns"] == [
        {"column": "label", "header": "Désignation"},
        {"column": "budgeted_amount", "header": budget, "ignored": "computed"},
        {"column": "previous_reestimated_amount", "header": previous, "ignored": "computed"},
        {"column": "reestimated_amount", "header": "Reste à engager", "ignored": "computed"},
    ]


@pytest.mark.requirement("WF-INTF-0120-A")
def test_days_on_a_line_other_than_labour_and_an_amount_on_a_labour_line_are_refused(
    review: Review,
) -> None:
    # As the import refuses them (``FIELD_NOT_ACCEPTED``), each by the column it fills; days that
    # are no number are refused as the same text typed in the hours.
    tree = review.tree
    supplies = line_named(tree, "Fournitures")
    rows = [["Jours restants", "Débours restant"], ["2", ""], ["", "40"]]
    plan = planned(tree, supplies, "label", rows, **REMAINING)
    assert [(each["row"], each["column"], each["code"]) for each in plan["rejected"]] == [
        (1, "hours", "FIELD_NOT_ACCEPTED"),
        (2, "unit_disbursement", "FIELD_NOT_ACCEPTED"),
    ]
    labour = line_named(tree, "Raccordement")
    plan = planned(tree, labour, "label", [["Jours restants"], ["deux"]], **REMAINING)
    assert [(each["column"], each["code"]) for each in plan["rejected"]] == [
        ("hours", "NUMBER_INVALID")
    ]


# --- Inserting and duplicating: a line not anticipated -----------------------------------------


@pytest.mark.requirement("WF-RAE-0050-A")
def test_a_line_inserted_is_not_anticipated_of_nought_budget_and_refused_under_a_completed_task(
    review: Review,
) -> None:
    # « Une ligne insérée ou dupliquée dans la grille du reste à engager est une ligne non
    # anticipée, de montant budgété nul (WF-RAE-0050), créée par les règles et les refus du geste
    # « Insérer une ligne » de cette grille : sous une tâche terminée, elle est refusée avec son
    # motif. »
    tree = review.tree
    supplies = line_named(tree, "Fournitures")
    rows = [
        ["Rôle ou catégorie", "Désignation", "Jours restants", "Débours restant"],
        ["Ingénieur (ING)", "Recette", "2", ""],
        ["Matériel électrique (606001)", "Nacelle", "", "300"],
    ]
    plan = planned(tree, supplies, "label", rows, **INSERTING)
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (2, 2, [])
    applied(tree, plan)
    created = _facet(tree, "Recette")
    assert (created["budgeted_amount"], created["reestimated_amount"]) == ("0.00", "1040.00")
    assert (Decimal(created["quantity"]), Decimal(created["hours"])) == (1, 16)
    hired = _facet(tree, "Nacelle")
    assert (hired["budgeted_amount"], hired["reestimated_amount"]) == ("0.00", "300.00")
    _complete(tree, "Banc")
    bench = line_named(tree, "Banc")
    plan = planned(tree, bench, "label", rows, **INSERTING)
    assert plan["created"] == 0
    assert {(each["code"], each["params"]["missing_condition"]) for each in plan["rejected"]} == {
        ("STATE_FORBIDS_OPERATION", "task_not_completed")
    }


@pytest.mark.requirement("WF-RAE-0050-A")
def test_a_line_duplicated_in_the_remaining_to_commit_is_of_nought_budget(review: Review) -> None:
    # « Une ligne insérée ou dupliquée [...] de montant budgété nul (WF-RAE-0050) » : « Dupliquer »
    # copie la ligne de la grille sous elle-même.
    tree = review.tree
    supplies = line_named(tree, "Fournitures")
    source = {
        "revision_id": tree.revision["revision_id"],
        "structure_id": tree.structure_id,
        "node_ids": [supplies["node_id"]],
    }
    plan = planned(tree, supplies, "label", [["Fournitures"]], source=source, **INSERTING)
    assert (plan["created"], plan["rejected"]) == (1, [])
    applied(tree, plan)
    copies = [
        item["estimate_line"]
        for item in tree.items()
        if item["kind"] == "estimate_line" and item["estimate_line"]["label"] == "Fournitures"
    ]
    assert sorted(each["budgeted_amount"] for each in copies) == ["0.00", "100.00"]


# --- The permission of the grid ----------------------------------------------------------------


@pytest.mark.story("US-4010")
def test_a_paste_in_the_remaining_to_commit_asks_for_its_write_at_its_preview(
    review: Review, stage: Scene, realm: TestRealm
) -> None:
    # « Le collage et « Dupliquer » y demandent ``remaining.write``, comme la saisie. »
    tree = review.tree
    supplies = line_named(tree, "Fournitures")
    other = signed_in(stage, realm, (*READS, "planning.write", "estimate.write"))
    sent = block(tree, supplies["node_id"], "quantity", [["2"]], **REMAINING)
    path = f"{tree.path}/nodes/paste-preview"
    assert refusal(tree.api.post(path, headers=other.headers, json=sent)) == REMAINING_MISSING
    copy = block(tree, supplies["node_id"], "label", [["x"]], **INSERTING)
    copy["source"] = {
        "revision_id": tree.revision["revision_id"],
        "structure_id": tree.structure_id,
        "node_ids": [supplies["node_id"]],
    }
    assert refusal(tree.api.post(path, headers=other.headers, json=copy)) == REMAINING_MISSING
    entering = signed_in(stage, realm, (*READS, "remaining.write"))
    plan = planned(tree, supplies, "quantity", [["2"]], entering, **REMAINING)
    assert (plan["accepted"], plan["rejected"]) == (1, [])


@pytest.mark.story("US-4010")
def test_a_paste_in_the_remaining_to_commit_asks_for_its_write_again_at_its_confirmation(
    review: Review, stage: Scene, realm: TestRealm
) -> None:
    # The plan previewed under ``remaining.write`` is refused once it is withdrawn; nothing written.
    tree = review.tree
    supplies = line_named(tree, "Fournitures")
    who = signed_in(stage, realm, (*READS, "remaining.write"))
    plan = planned(tree, supplies, "quantity", [["2"]], who, **REMAINING)
    _regrant(stage, who, "planning.write", "estimate.write")
    before = (counter(tree), tree.items())
    assert refusal(apply(tree, plan, who)) == REMAINING_MISSING
    assert (counter(tree), tree.items()) == before


@pytest.mark.story("US-4010")
def test_a_paste_that_writes_nothing_in_the_remaining_to_commit_asks_for_its_write_all_the_same(
    review: Review, stage: Scene, realm: TestRealm
) -> None:
    # The permissions of a block are read on the cells that remain (#5819), but the grid asks for
    # ``remaining.write`` as its entry does, before any cell is read: a block whose cells all say
    # what the line holds, or fall on the budget set aside, is refused all the same, at its
    # preview as at its confirmation, to whoever holds the two other writes.
    tree = review.tree
    supplies = line_named(tree, "Fournitures")
    other = signed_in(stage, realm, (*READS, "planning.write", "estimate.write"))
    path = f"{tree.path}/nodes/paste-preview"
    for column, cells in (("quantity", [["1"]]), ("budgeted_amount", [["999"]])):
        sent = block(tree, supplies["node_id"], column, cells, **REMAINING)
        assert refusal(tree.api.post(path, headers=other.headers, json=sent)) == REMAINING_MISSING
    who = signed_in(stage, realm, (*READS, "remaining.write"))
    plan = planned(tree, supplies, "quantity", [["1"]], who, **REMAINING)
    assert (plan["accepted"], plan["rejected"]) == (0, [])
    _regrant(stage, who, "planning.write", "estimate.write")
    before = (counter(tree), tree.items())
    assert refusal(apply(tree, plan, who)) == REMAINING_MISSING
    assert (counter(tree), tree.items()) == before


@pytest.mark.story("US-4010")
def test_a_paste_that_re_estimated_lines_asks_for_its_write_at_its_undoing_and_redoing(
    review: Review, stage: Scene, realm: TestRealm
) -> None:
    # « Le collage et « Dupliquer » y demandent ``remaining.write``, comme la saisie » : la saisie
    # le demande à l'annulation (#2774), le collage de même (#5894). Un contributeur qui ne tient
    # plus que ``estimate.write`` est refusé, à l'annulation puis au rétablissement ; le titulaire
    # de ``remaining.write`` défait et refait.
    tree = review.tree
    supplies = line_named(tree, "Fournitures")
    who = signed_in(stage, realm, (*READS, "remaining.write"))
    applied(tree, planned(tree, supplies, "quantity", [["2"]], who, **REMAINING), who)
    _regrant(stage, who, "estimate.write")
    assert refusal(undo(tree, who)) == REMAINING_MISSING
    _regrant(stage, who, "remaining.write")
    undone(tree, who)
    assert _facet(tree, "Fournitures")["quantity"] == "1"
    _regrant(stage, who, "estimate.write")
    assert refusal(redo(tree, who)) == REMAINING_MISSING
    _regrant(stage, who, "remaining.write")
    redone(tree, who)
    assert _facet(tree, "Fournitures")["quantity"] == "2"
