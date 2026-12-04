# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A block pasted in inserting, its columns matched by their headers (US-3970/L1).

A first row is read as headers when one of its cells is a header the grid shows, or one of the
export of the grid, and none reads as a number or a date; its columns are then matched by them, in
any order, a column unknown, computed or not carried set aside and named (EP-31, decisions 2, 3).
In inserting, every row creates a node below the active row, of the kind the grid enters — a task
in the planning, a line in the estimate (decision 6) —, by the rules of ``createNode``; nothing
that exists is written, and the paste is one entry of the history. Every answer is checked against
the contract, on the main structure of the current revision of a project its manager made
(``nodes_support``), its categories rated (``estimate_support``).
"""

from typing import TYPE_CHECKING, Any

import paste_support
import pytest
from estimate_support import Costing, Lines, costing
from history_support import counter, redone, undone
from nodes_support import refusal, signed_in
from paste_support import apply, block
from projects_support import PROJECTS

from waterfall.core.estimate.excel.writer import LINE_HEADERS
from waterfall.core.estimate.pasting import ROLE_OR_CATEGORY, export_headers
from waterfall.core.planning.interface import PasteShown, ShownColumn
from waterfall.core.planning.paste_matching import header_key, matched

if TYPE_CHECKING:
    from nodes_support import Tree
    from projects_support import Person, Scene
    from realm import TestRealm

    from waterfall.core.history.interface import NodeColumn

stage, tree, who = paste_support.stage, paste_support.tree, paste_support.who
MATERIAL = "Matériel électrique (606001)"
ENGINEER = "Ingénieur (ING)"
# The columns the planning shows, in their order on the screen, with their headers in French.
PLANNING: list[tuple[NodeColumn, str]] = [
    ("label", "Nom"),
    ("duration", "Durée"),
    ("description", "Description"),
]
# The columns the estimate shows, with their headers in French.
ESTIMATE = [
    ("label", "Libellé"),
    ("cost_category", "Catégorie"),
    ("resource_role", "Rôle"),
    ("quantity", "Quantité"),
    ("hours", "Heures"),
    ("unit_disbursement", "Débours unitaire"),
    ("base_amount", "Montant"),
]


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines of the scene name, rated for the year."""
    return costing(stage.database)


@pytest.fixture
def lines(tree: Tree) -> Lines:
    """Give the lines of the main structure."""
    return Lines(tree)


def inserting(
    tree: Tree,
    target: dict[str, Any],
    rows: list[list[str]],
    grid: str = "planning",
    who: Person | None = None,
) -> Any:
    """Preview a block pasted on the label of a row of a grid that shows its columns; the answer."""
    shown = PLANNING if grid == "planning" else ESTIMATE
    sent = block(
        tree,
        target["node_id"],
        "label",
        rows,
        mode="insert",
        grid=grid,
        shown_columns=[{"column": column, "header": header} for column, header in shown],
        target_rows=[],
    )
    headers = (who or tree.stage.manager).headers
    return tree.api.post(f"{tree.path}/nodes/paste-preview", headers=headers, json=sent)


def plan_of(
    tree: Tree,
    target: dict[str, Any],
    rows: list[list[str]],
    grid: str = "planning",
    who: Person | None = None,
) -> Any:
    """Preview a block that must be previewed; give the plan."""
    answer = inserting(tree, target, rows, grid, who)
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


def outline(tree: Tree) -> list[str]:
    """Read the labels of the nodes of the structure in the order of the plan, lines included."""
    return [
        each["task"]["label"] if each["kind"] == "task" else each["estimate_line"]["label"]
        for each in tree.items()
    ]


def material(costs: Costing, label: str) -> dict[str, Any]:
    """Give a line of material, of one unit at 350.00."""
    held = {"quantity": "1", "cost_category_id": str(costs.material), "unit_disbursement": "350.00"}
    return {**held, "label": label}


# --- In inserting, with headers ------------------------------------------------------------------


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_block_with_headers_in_another_order_is_pasted_in_inserting_and_creates_the_rows(
    tree: Tree,
) -> None:
    # Vérif : « Un bloc de tableur dont les colonnes sont dans un autre ordre que la grille, avec
    # ses en-têtes, est collé en insérant et crée les lignes attendues. » — the description first,
    # the label then, the duration last; below « Étude », after its subtask, before « Travaux ».
    study = tree.made("Étude")
    under = tree.made("Relevés", parent_id=study["node_id"])
    works = tree.made("Travaux")
    rows = [["Description", "nom", " DURÉE "], ["Amont", "Essais", "2"], ["Aval", "Recette", "3"]]
    before = (counter(tree), tree.items())
    plan = plan_of(tree, study, rows)
    assert plan["headers"] is True
    assert plan["columns"] == [
        {"column": "description", "header": "Description"},
        {"column": "label", "header": "nom"},
        {"column": "duration", "header": " DURÉE "},
    ]
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (2, 2, [])
    assert (counter(tree), tree.items()) == before
    body = confirmed(tree, plan)
    assert outline(tree) == ["Étude", "Relevés", "Essais", "Recette", "Travaux"]
    made = {each["task"]["label"]: each for each in tree.items()}
    assert [made[label]["parent_id"] for label in ("Essais", "Recette")] == [None, None]
    assert made["Relevés"]["parent_id"] == study["node_id"]
    assert [made[label]["task"]["description"] for label in ("Essais", "Recette")] == [
        "Amont",
        "Aval",
    ]
    assert [made[label]["task"]["duration"]["value"] for label in ("Essais", "Recette")] == [
        "2",
        "3",
    ]
    # The answer names the tasks created, and « Travaux », whose rank they moved; nothing that
    # exists is written.
    named = {each["node_id"] for each in body["nodes"]}
    assert named == {made["Essais"]["node_id"], made["Recette"]["node_id"], works["node_id"]}
    assert made["Étude"]["task"]["label"] == "Étude"
    assert under["node_id"] not in named


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_block_without_headers_follows_the_columns_shown_in_inserting_too(tree: Tree) -> None:
    # Écart de US-3970 : « Un bloc sans en-têtes suit les colonnes affichées » vaut aussi en
    # insérant ; inserting on the last task adds at the end.
    study = tree.made("Étude")
    plan = plan_of(tree, study, [["Essais", "4"]])
    assert plan["headers"] is False
    assert plan["columns"] == [{"column": "label"}, {"column": "duration"}]
    confirmed(tree, plan)
    assert outline(tree) == ["Étude", "Essais"]
    assert tree.items()[1]["task"]["duration"]["value"] == "4"


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_row_refused_in_inserting_is_not_created_and_the_others_are(tree: Tree) -> None:
    # Écart : « Un bloc dont une cellule porte [une valeur refusée] signale cette ligne ; confirmé,
    # il écrit les autres lignes et non celle-ci » — rejoué en insérant : the row whose duration is
    # no number, and the row without a label, which ``createNode`` requires, create nothing.
    study, works = tree.made("Étude"), tree.made("Travaux")
    rows = [["Nom", "Durée"], ["Essais", "dix"], ["", "2"], ["Recette", "1"]]
    plan = plan_of(tree, study, rows)
    assert (plan["accepted"], plan["created"]) == (1, 1)
    assert reasons(plan) == [(1, "duration", "NUMBER_INVALID"), (2, "label", "VALIDATION_FAILED")]
    body = confirmed(tree, plan)
    assert reasons(body) == reasons(plan)
    assert outline(tree) == ["Étude", "Recette", "Travaux"]
    assert tree.node(works["node_id"])["task"]["label"] == "Travaux"


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_paste_in_inserting_is_one_entry_undone_and_redone_whole(tree: Tree, who: Person) -> None:
    # « Un collage en insérant est une seule entrée de l'historique : son annulation supprime les
    # lignes qu'il a créées, son rétablissement les recrée. »
    study, works = tree.made("Étude", who=who), tree.made("Travaux", who=who)
    plan = plan_of(tree, study, [["Nom"], ["Essais"], ["Recette"]], who=who)
    confirmed(tree, plan, who)
    assert outline(tree) == ["Étude", "Essais", "Recette", "Travaux"]
    undone(tree, who)
    assert outline(tree) == ["Étude", "Travaux"]
    assert tree.node(works["node_id"])["task"]["label"] == "Travaux"
    redone(tree, who)
    assert outline(tree) == ["Étude", "Essais", "Recette", "Travaux"]
    # One entry: undone once more, the paste goes, and the tasks made before it stay.
    undone(tree, who)
    assert outline(tree) == ["Étude", "Travaux"]


@pytest.mark.story("US-3970")
def test_a_task_inserted_from_a_subtask_is_its_sibling(tree: Tree) -> None:
    # « chaque ligne du bloc crée une tâche, sœur de la tâche active, après elle et ses
    # subordonnées » : from a subtask, under the same parent, before its next sibling.
    phase = tree.made("Phase")
    first = tree.made("Un", parent_id=phase["node_id"])
    tree.made("Deux", parent_id=phase["node_id"])
    confirmed(tree, plan_of(tree, first, [["Un bis"]]))
    assert outline(tree) == ["Phase", "Un", "Un bis", "Deux"]
    made = {each["task"]["label"]: each for each in tree.items()}
    assert made["Un bis"]["parent_id"] == phase["node_id"]


# --- The headers ---------------------------------------------------------------------------------


@pytest.mark.story("US-3970")
def test_a_header_unknown_hidden_or_computed_is_set_aside_and_named_without_refusing(
    tree: Tree,
) -> None:
    # « Une colonne inconnue ou calculée est ignorée, et l'aperçu la nomme » ; l'en-tête d'une
    # colonne masquée — the mode, not shown — is unknown; a computed column shown is computed.
    study = tree.made("Étude")
    sent = block(
        tree,
        study["node_id"],
        "label",
        [["Nom", "Mode", "Marge totale", "Remarque"], ["Essais", "Manuel", "3", "x"]],
        mode="insert",
        grid="planning",
        shown_columns=[
            {"column": "label", "header": "Nom"},
            {"column": "total_float", "header": "Marge totale"},
        ],
        target_rows=[],
    )
    answer = tree.api.post(
        f"{tree.path}/nodes/paste-preview", headers=tree.stage.manager.headers, json=sent
    )
    assert answer.status_code == 200, answer.text
    plan = answer.json()
    assert plan["columns"] == [
        {"column": "label", "header": "Nom"},
        {"header": "Mode", "ignored": "unknown"},
        {"column": "total_float", "header": "Marge totale", "ignored": "computed"},
        {"header": "Remarque", "ignored": "unknown"},
    ]
    assert (plan["accepted"], plan["rejected"]) == (1, [])
    confirmed(tree, plan)
    assert tree.items()[1]["task"]["scheduling_mode"] == "automatic"


@pytest.mark.story("US-3970")
@pytest.mark.parametrize(
    "first",
    [
        ["Nom", "3"],
        ["Nom", "31/12/2026"],
        ["Essais", "Relevés"],
    ],
    ids=["number", "date", "no-known-header"],
)
def test_a_first_row_with_a_number_a_date_or_no_known_header_is_no_row_of_headers(
    tree: Tree, first: list[str]
) -> None:
    # « une première ligne est lue comme en-têtes si au moins une cellule est un en-tête connu et
    # qu'aucune ne se lit comme un nombre ou une date » (décision 3).
    study = tree.made("Étude")
    shown = PasteShown(
        "insert", "planning", "fr", tuple(ShownColumn(c, h) for c, h in PLANNING[:2])
    )
    assert matched(shown, "label", ("label", "duration"), [first]).headers is False
    plan = plan_of(tree, study, [[*first, ""]])
    assert plan["headers"] is False


@pytest.mark.story("US-3970")
def test_a_header_is_compared_without_its_case_nor_its_spaces() -> None:
    assert header_key(" Délai de paiement(J) ") == header_key("Délai de paiement (j)")
    assert header_key("MAIN-D’ŒUVRE") == header_key("Main-d’œuvre")
    assert header_key("Nom ") == header_key("nom")


@pytest.mark.story("US-3970")
def test_the_headers_hold_in_replacing_too(tree: Tree) -> None:
    # « Les en-têtes valent aussi en remplaçant » : the row under the headers writes the active row.
    study, works = tree.made("Étude"), tree.made("Travaux")
    sent = block(
        tree,
        study["node_id"],
        "label",
        [["Durée", "Nom"], ["5", "Étude bis"], ["2", "Travaux bis"]],
        grid="planning",
        shown_columns=[{"column": c, "header": h} for c, h in PLANNING],
        target_rows=[study["node_id"], works["node_id"]],
    )
    answer = tree.api.post(
        f"{tree.path}/nodes/paste-preview", headers=tree.stage.manager.headers, json=sent
    )
    assert answer.status_code == 200, answer.text
    plan = answer.json()
    assert (plan["headers"], plan["accepted"], plan["created"]) == (True, 2, 0)
    confirmed(tree, plan)
    assert outline(tree) == ["Étude bis", "Travaux bis"]
    assert tree.items()[0]["task"]["duration"]["value"] == "5"


# --- The estimate and its export -----------------------------------------------------------------


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_block_copied_from_the_export_of_the_estimate_is_pasted_as_it_is(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # « Un bloc copié d'un onglet de lignes de l'export du devis se colle tel quel : « Rôle ou
    # catégorie » remplit le rôle ou la catégorie selon ce que la cellule nomme, « Désignation » le
    # libellé, et une désignation vide donne le libellé que l'import compose ; « Tâche » est
    # ignorée et nommée : les lignes vont sous la ligne active. » — inserted on the task, at the end
    # of its lines; the computed « Montant » is set aside, « ID ligne » too.
    study = tree.made("Étude")
    lines.made(study, None, **material(costs, "Câble"))
    other = tree.made("Travaux")
    rows = [
        [
            "Tâche",
            "Rôle ou catégorie",
            "Désignation",
            "Quantité",
            "Heures",
            "Débours unitaire",
            "Montant",
            "ID ligne",
        ],
        ["1 Travaux", ENGINEER, "", "2", "7,5", "", "975", ""],
        ["1 Travaux", MATERIAL, "Gaine", "3", "", "12,50", "37,5", ""],
    ]
    plan = plan_of(tree, study, rows, grid="estimate")
    assert plan["headers"] is True
    assert plan["columns"] == [
        {"header": "Tâche", "ignored": "not_carried"},
        {"column": "resource_role", "header": "Rôle ou catégorie"},
        {"column": "label", "header": "Désignation"},
        {"column": "quantity", "header": "Quantité"},
        {"column": "hours", "header": "Heures"},
        {"column": "unit_disbursement", "header": "Débours unitaire"},
        {"column": "base_amount", "header": "Montant", "ignored": "computed"},
        {"header": "ID ligne", "ignored": "not_carried"},
    ]
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (2, 2, [])
    confirmed(tree, plan)
    assert outline(tree) == ["Étude", "Câble", "Étude — Ingénieur", "Gaine", "Travaux"]
    made = [each for each in tree.items() if each["kind"] == "estimate_line"][1:]
    assert all(each["parent_id"] == study["node_id"] for each in made)
    engineer, gaine = (each["estimate_line"] for each in made)
    assert (engineer["resource_role_id"], engineer["quantity"], engineer["hours"]) == (
        str(costs.role),
        "2",
        "7.5",
    )
    assert (gaine["cost_category_id"], gaine["unit_disbursement"]) == (
        str(costs.material),
        "12.50",
    )
    assert tree.node(other["node_id"])["task"]["label"] == "Travaux"


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_line_inserted_on_a_line_goes_right_after_it_and_moves_the_next(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # « juste après la ligne de devis active » ; the answer names the line created and the line
    # whose rank it moved, and writes nothing of either line that exists.
    study = tree.made("Étude")
    first = lines.made(study, None, **material(costs, "Un"))["nodes"][0]
    second = lines.made(study, None, **material(costs, "Deux"))["nodes"][0]
    plan = plan_of(
        tree,
        first,
        [["Libellé", "Catégorie", "Quantité"], ["Un bis", "Matériel électrique", "1"]],
        grid="estimate",
    )
    body = confirmed(tree, plan)
    assert outline(tree) == ["Étude", "Un", "Un bis", "Deux"]
    named = [each["node_id"] for each in body["nodes"]]
    created = tree.items()[2]["node_id"]
    assert set(named) == {created, second["node_id"]}
    assert tree.node(first["node_id"])["estimate_line"]["quantity"] == "1"


@pytest.mark.requirement("WF-IHM-0050-A")
@pytest.mark.usefixtures("costs")
def test_an_unknown_role_or_category_of_the_export_is_refused_on_the_role(tree: Tree) -> None:
    # Écart : « Un bloc dont une cellule porte une catégorie inconnue signale cette ligne ;
    # confirmé, il écrit les autres lignes et non celle-ci » — rejoué en insérant, sur l'export : a
    # code no role nor category bears is refused as the import refuses it.
    study = tree.made("Étude")
    rows = [
        ["Désignation", "Rôle ou catégorie", "Quantité", "Débours unitaire"],
        ["Gaine", "Fantôme (XYZ)", "1", "5"],
        ["Câble", MATERIAL, "1", "5"],
    ]
    plan = plan_of(tree, study, rows, grid="estimate")
    assert reasons(plan) == [(1, "resource_role", "UNKNOWN_RESOURCE_ROLE")]
    body = confirmed(tree, plan)
    assert reasons(body) == reasons(plan)
    assert outline(tree) == ["Étude", "Câble"]


@pytest.mark.story("US-3970")
@pytest.mark.usefixtures("costs")
def test_the_subproject_of_the_export_is_read_by_its_code(stage: Scene, tree: Tree) -> None:
    # The export writes the code of the subproject (annex B), the grid its label: the cell is read
    # by its label, then by its code; « Délai de paiement (j) », hidden, is a header of the export.
    created = tree.api.post(
        f"{PROJECTS}/{stage.project['project_id']}/subprojects",
        headers=stage.manager.headers,
        json={"code": "SP-CMD", "label": "Poste de commande"},
    )
    assert created.status_code == 201, created.text
    study = tree.made("Étude")
    rows = [
        ["Désignation", "Rôle ou catégorie", "Quantité", "Sous-projet", "Délai de paiement (j)"],
        ["Câble", MATERIAL, "1", "SP-CMD", "30"],
        ["Gaine", MATERIAL, "1", "Poste de commande", ""],
    ]
    plan = plan_of(tree, study, rows, grid="estimate")
    assert (plan["accepted"], plan["rejected"]) == (2, [])
    confirmed(tree, plan)
    made = [each["estimate_line"] for each in tree.items() if each["kind"] == "estimate_line"]
    subproject = created.json()["subproject_id"]
    assert [(each["subproject_id"], each["payment_delay_days"]) for each in made] == [
        (subproject, 30),
        (subproject, 0),
    ]


@pytest.mark.story("US-3970")
@pytest.mark.usefixtures("costs")
def test_whoever_writes_the_estimate_alone_inserts_lines_from_a_task(
    stage: Scene, tree: Tree, realm: TestRealm
) -> None:
    # The lines inserted from a task are no columns of a task's own (#2775): the estimate's
    # writer creates them; the planning's columns stay refused to whoever does not hold them.
    reads = ("planning.read", "estimate.read", "remaining.read")
    estimating = signed_in(stage, realm, permissions=(*reads, "estimate.write"))
    study = tree.made("Étude")
    rows = [["Libellé", "Catégorie", "Quantité"], ["Câble", "Matériel électrique", "1"]]
    plan = plan_of(tree, study, rows, grid="estimate", who=estimating)
    confirmed(tree, plan, estimating)
    assert outline(tree) == ["Étude", "Câble"]
    refused = inserting(tree, study, [["Nom", "Durée"], ["Essais", "2"]], who=estimating)
    assert refusal(refused) == (403, "PERMISSION_MISSING", {"missing_permission": "planning.write"})


@pytest.mark.story("US-3970")
def test_the_headers_of_the_export_are_those_of_its_tabs_of_lines() -> None:
    # Les en-têtes de l'export sont ceux de ``LINE_COLUMNS`` (notes d'US-3970).
    headers = export_headers()
    assert list(headers) == list(LINE_HEADERS)
    assert headers["Rôle ou catégorie"].cell == ROLE_OR_CATEGORY
    assert {header for header, each in headers.items() if each.ignored is None} == {
        "Rôle ou catégorie",
        "Désignation",
        "Quantité",
        "Heures",
        "Débours unitaire",
        "Délai de paiement (j)",
        "Sous-projet",
    }
    assert {header for header, each in headers.items() if each.ignored == "not_carried"} == {
        "Tâche",
        "ID ligne",
    }
