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
from uuid import UUID, uuid4

import paste_support
import pytest
from estimate_support import Costing, Lines, costing
from history_support import counter, redone, undone
from nodes_support import refusal, set_progress, signed_in
from paste_support import apply, block
from projects_support import PROJECTS
from sqlalchemy import select, update

from waterfall.core.cost_settings.interface import CostCategoryDraft, create_cost_category
from waterfall.core.cost_settings.tables import CostCategory, CostType
from waterfall.core.estimate import pasting
from waterfall.core.estimate.pasting import ROLE_OR_CATEGORY, export_headers
from waterfall.core.planning.interface import ESTIMATE_GRID, PasteShown, ShownColumn
from waterfall.core.planning.paste_matching import header_key, matched
from waterfall.core.planning.tables import Node
from waterfall.platform.audit import Act
from waterfall.platform.database import utc_now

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
    **told: Any,
) -> Any:
    """Preview a block pasted on the label of a row of a grid that shows its columns; the answer.

    ``told`` replaces what the grid sends besides the block, the language for one.
    """
    shown = PLANNING if grid == "planning" else ESTIMATE
    sent = block(
        tree,
        target["node_id"],
        "label",
        rows,
        **{
            "mode": "insert",
            "grid": grid,
            "shown_columns": [{"column": column, "header": header} for column, header in shown],
            "target_rows": [],
            **told,
        },
    )
    headers = (who or tree.stage.manager).headers
    return tree.api.post(f"{tree.path}/nodes/paste-preview", headers=headers, json=sent)


def plan_of(
    tree: Tree,
    target: dict[str, Any],
    rows: list[list[str]],
    grid: str = "planning",
    who: Person | None = None,
    **told: Any,
) -> Any:
    """Preview a block that must be previewed; give the plan."""
    answer = inserting(tree, target, rows, grid, who, **told)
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


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-IHM-0050-A")
def test_the_dates_of_an_automatic_task_inserted_are_ignored_and_counted_a_manual_one_writes_them(
    tree: Tree,
) -> None:
    # « Collées en insérant comme un texte, les dates d'une tâche automatique sont ignorées et
    # dites à l'aperçu » (#5754): a row whose mode is not « Manuel » creates an automatic task, its
    # dates neither written nor refused — an unreadable one neither —, and the preview counts it;
    # « Manuel » writes its dates; a date never changes a mode.
    study = tree.made("Étude")
    shown = [{"column": column, "header": header} for column, header in PLANNING[:1]]
    shown += [
        {"column": "scheduling_mode", "header": "Mode"},
        {"column": "start", "header": "Début"},
        {"column": "finish", "header": "Fin"},
    ]
    rows = [
        ["Nom", "Mode", "Début", "Fin"],
        ["Essais", "", "04/11/2026", "05/11/2026"],
        ["Recette", "Automatique", "demain", ""],
        ["Réglage", "Manuel", "04/11/2026", "05/11/2026"],
        ["Mise en service", "Automatique", "", ""],
    ]
    plan = plan_of(tree, study, rows, shown_columns=shown)
    counted = (plan["accepted"], plan["created"], plan["rejected"], plan["ignored_dates"])
    assert counted == (4, 4, [], 2)
    body = confirmed(tree, plan)
    assert reasons(body) == []
    assert outline(tree) == ["Étude", "Essais", "Recette", "Réglage", "Mise en service"]
    created = {each["task"]["label"]: each["task"] for each in tree.items()}
    automatic = created["Essais"]
    assert automatic["scheduling_mode"] == "automatic"
    assert automatic["start"]["date"] != "2026-11-04"
    manual = created["Réglage"]
    assert manual["scheduling_mode"] == "manual"
    assert (manual["start"]["date"], manual["finish"]["date"]) == ("2026-11-04", "2026-11-05")


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_paste_in_replacing_counts_no_date_ignored(tree: Tree) -> None:
    # The dates a row ignores are those of a task inserted: in replacing, a date of an automatic
    # task that changes is refused with its motive, as before (#5750), and none is counted.
    study = tree.made("Étude")
    sent = block(
        tree,
        study["node_id"],
        "start",
        [["05/11/2026"]],
        shown_columns=[{"column": "start", "header": "Début"}],
    )
    answer = tree.api.post(
        f"{tree.path}/nodes/paste-preview", headers=tree.stage.manager.headers, json=sent
    )
    assert answer.status_code == 200, answer.text
    plan = answer.json()
    assert (plan["ignored_dates"], reasons(plan)) == (0, [(0, "start", "COMPUTED_VALUE")])


@pytest.mark.story("US-3980")
@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_task_created_in_replacing_keeps_the_refusal_of_its_dates(tree: Tree) -> None:
    # Only the insertion ignores the dates of an automatic task it creates (#5754): a row past the
    # last row, which creates a task in replacing, has its date refused as computed, none counted.
    study = tree.made("Étude")
    sent = block(
        tree,
        study["node_id"],
        "label",
        [["Étude"], ["Essais", "", "", "", "05/11/2026"]],
        shown_columns=[
            {"column": "label", "header": "Nom"},
            {"column": "description", "header": "Description"},
            {"column": "scheduling_mode", "header": "Mode"},
            {"column": "duration", "header": "Durée"},
            {"column": "start", "header": "Début"},
        ],
    )
    answer = tree.api.post(
        f"{tree.path}/nodes/paste-preview", headers=tree.stage.manager.headers, json=sent
    )
    assert answer.status_code == 200, answer.text
    plan = answer.json()
    assert (plan["ignored_dates"], reasons(plan)) == (0, [(1, "start", "COMPUTED_VALUE")])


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
@pytest.mark.story("US-4660")
def test_the_headers_of_the_export_are_those_of_its_tabs_of_lines() -> None:
    # Les en-têtes de l'export sont ceux de ``LINE_COLUMNS`` (notes d'US-3970).
    headers = export_headers(ESTIMATE_GRID)
    assert list(headers) == [
        "Tâche",
        "Description de la tâche",
        "Rôle ou catégorie",
        "Désignation",
        "Quantité",
        "Heures",
        "Débours unitaire",
        "Délai de paiement (j)",
        "Sous-projet",
        "Nature",
        "Code comptable",
        "Service",
        "Taux horaire",
        "Heures totales",
        "Main-d’œuvre",
        "Débours",
        "Montant (année de réf.)",
        "Montant réestimé",
        "ID ligne",
        "Type",
        # The headers of the exports before US-4660, still pasted (US-4660).
        "Montant",
        "Montant Waterfall",
    ]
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
    # The headers of an amount name the column of the grid they stand for, set aside as computed;
    # the others, which the grid has not as a column, name none, the reason saying why.
    for base, reestimated in (
        ("Montant (année de réf.)", "Montant réestimé"),
        ("Montant", "Montant Waterfall"),
    ):
        amounts = (headers[base], headers[reestimated])
        assert [(each.column, each.ignored) for each in amounts] == [
            ("base_amount", "computed"),
            ("reestimated_amount", "computed"),
        ]
    assert (headers["Nature"].column, headers["Nature"].ignored) == (None, "computed")
    assert (headers["Tâche"].column, headers["Tâche"].ignored) == (None, "not_carried")


# --- What a block reads, and in which language ---------------------------------------------------


def replacing(
    tree: Tree,
    target: dict[str, Any],
    rows: list[list[str]],
    columns: list[tuple[str, str]],
) -> Any:
    """Preview a block pasted in replacing on a line of the estimate, the only row shown."""
    sent = block(
        tree,
        target["node_id"],
        "label",
        rows,
        grid="estimate",
        shown_columns=[{"column": column, "header": header} for column, header in columns],
        target_rows=[target["node_id"]],
    )
    return tree.api.post(
        f"{tree.path}/nodes/paste-preview", headers=tree.stage.manager.headers, json=sent
    )


@pytest.mark.requirement("WF-IHM-0050-A")
@pytest.mark.parametrize(
    ("language", "first", "headed"),
    [
        ("fr", ["Nom", "1,5"], False),
        ("en", ["Nom", "1,5"], True),
        ("fr", ["Nom", "1.5"], True),
        ("en", ["Nom", "1.5"], False),
    ],
)
def test_a_first_row_is_headers_or_values_by_the_language_of_the_user(
    tree: Tree, language: str, first: list[str], headed: bool
) -> None:
    # « dans la langue de l'utilisateur » (US-3970, décision 3) : « 1,5 » est un nombre en français
    # et n'en est pas un en anglais, « 1.5 » l'inverse ; une cellule qui se lit comme un nombre
    # empêche la première ligne d'être des en-têtes.
    study = tree.made("Étude")
    plan = plan_of(tree, study, [first, ["Essais", "2"]], language=language)
    assert plan["headers"] is headed
    assert plan["accepted"] == (1 if headed else 2)


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_refusal_counts_the_row_of_headers_as_the_row_zero_of_the_block(tree: Tree) -> None:
    # `PasteRejection.row` est l'indice dans `rows`, la ligne d'en-têtes comprise : la première
    # ligne de valeurs est la ligne 1 ; la ligne d'en-têtes n'est ni écrite ni comptée dans
    # `accepted`. En anglais, en remplaçant.
    study, works = tree.made("Étude"), tree.made("Travaux")
    rows = [["Durée", "Nom"], ["abc", "Étude bis"], ["2", "Travaux bis"]]
    sent = block(
        tree,
        study["node_id"],
        "label",
        rows,
        grid="planning",
        language="en",
        shown_columns=[{"column": c, "header": h} for c, h in PLANNING],
        target_rows=[study["node_id"], works["node_id"]],
    )
    answer = tree.api.post(
        f"{tree.path}/nodes/paste-preview", headers=tree.stage.manager.headers, json=sent
    )
    assert answer.status_code == 200, answer.text
    plan = answer.json()
    assert (plan["headers"], plan["accepted"], reasons(plan)) == (
        True,
        1,
        [(1, "duration", "NUMBER_INVALID")],
    )
    assert confirmed(tree, plan)["rejected"] == plan["rejected"]
    assert outline(tree) == ["Étude", "Travaux bis"]


@pytest.mark.requirement("WF-IHM-0050-A")
@pytest.mark.story("US-3970")
def test_a_header_given_twice_fills_its_column_once_and_names_the_second_set_aside(
    tree: Tree,
) -> None:
    # Two headers of one column — « Nom » twice — fill it once, by the first; the second is named
    # and its cells written nowhere, none overwriting the other in silence.
    study = tree.made("Étude")
    plan = plan_of(tree, study, [["Nom", "Durée", "nom"], ["Essais", "2", "Autre"]])
    assert plan["columns"] == [
        {"column": "label", "header": "Nom"},
        {"column": "duration", "header": "Durée"},
        {"column": "label", "header": "nom", "ignored": "duplicate"},
    ]
    assert (plan["accepted"], plan["rejected"]) == (1, [])
    confirmed(tree, plan)
    assert outline(tree) == ["Étude", "Essais"]


@pytest.mark.requirement("WF-IHM-0050-A")
@pytest.mark.story("US-3970")
def test_an_insertion_does_not_read_the_rows_shown(tree: Tree) -> None:
    # `target_rows` est « absent en insérant » : un nœud inconnu qu'il nomme n'est pas lu (404 en
    # remplaçant), le bloc est collé.
    study = tree.made("Étude")
    plan = plan_of(tree, study, [["Essais"]], target_rows=[str(uuid4())])
    assert (plan["accepted"], plan["created"]) == (1, 1)


# --- The estimate: what the cells of the export name ---------------------------------------------


@pytest.fixture
def spied(monkeypatch: pytest.MonkeyPatch) -> dict[str, int]:
    """Count the reads of the catalogues and of the reference the estimate makes for a block."""
    calls = {"roles": 0, "categories": 0, "subprojects": 0, "reference": 0}

    def spy(name: str, read: str) -> None:
        original = getattr(pasting, read)

        def counted(*args: Any) -> Any:
            calls[name] += 1
            return original(*args)

        monkeypatch.setattr(pasting, read, counted)

    spy("roles", "roles_labelled")
    spy("categories", "categories_labelled")
    spy("subprojects", "subprojects_labelled")
    spy("reference", "reference_of")
    return calls


@pytest.mark.requirement("WF-IHM-0050-A")
@pytest.mark.usefixtures("costs")
def test_the_catalogues_are_read_only_for_the_columns_of_names_the_block_gives(
    tree: Tree, spied: dict[str, int]
) -> None:
    # #5663 : un bloc « Libellé » et « Quantité » ne lit aucun catalogue ; un bloc dont une colonne
    # est « Rôle » ne lit que celui des rôles, une seule fois pour toutes ses lignes.
    study = tree.made("Étude")
    plan_of(tree, study, [["Libellé", "Quantité"], ["Câble", "1"], ["Gaine", "2"]], grid="estimate")
    assert spied == {"roles": 0, "categories": 0, "subprojects": 0, "reference": 0}
    rows = [["Libellé", "Rôle", "Heures"], ["A", "Ingénieur", "1"], ["B", "ingénieur", "2"]]
    plan = plan_of(tree, study, rows, grid="estimate")
    assert plan["accepted"] == 2
    assert spied == {"roles": 1, "categories": 0, "subprojects": 0, "reference": 0}


@pytest.mark.requirement("WF-IHM-0050-A")
@pytest.mark.usefixtures("costs")
def test_the_reference_is_read_once_for_a_block_at_its_preview_and_at_its_confirmation(
    tree: Tree, spied: dict[str, int]
) -> None:
    # Les lignes d'un bloc de « Rôle ou catégorie » partagent une lecture de la référence : une à
    # l'aperçu, une à la confirmation, qui juge de nouveau, quel que soit le nombre de lignes.
    study = tree.made("Étude")
    rows = [["Désignation", "Rôle ou catégorie", "Quantité"]]
    rows += [[f"Ligne {each}", MATERIAL, "1"] for each in range(5)]
    plan = plan_of(tree, study, rows, grid="estimate")
    assert (plan["accepted"], spied["reference"]) == (5, 1)
    confirmed(tree, plan)
    assert spied["reference"] == 2


@pytest.mark.requirement("WF-IHM-0050-A")
@pytest.mark.story("US-3970")
def test_a_category_of_provision_named_by_the_export_is_refused_on_the_column_of_the_role(
    stage: Scene, tree: Tree, costs: Costing
) -> None:
    # Un refus de l'entrée qui tombe sur la catégorie tombe sur « Rôle ou catégorie », que le plan
    # nomme `resource_role` : la grille n'a pas d'autre colonne pour cette cellule.
    with stage.database.transaction() as session:
        label, code = session.execute(
            select(CostCategory.label, CostCategory.accounting_code).where(
                CostCategory.id == costs.provision
            )
        ).one()
    study = tree.made("Étude")
    cell = f"{label} ({code})"
    rows = [["Désignation", "Rôle ou catégorie", "Débours unitaire"], ["Aléa", cell, "9"]]
    plan = plan_of(tree, study, rows, grid="estimate")
    assert (plan["accepted"], reasons(plan)) == (
        0,
        [(1, "resource_role", "PROVISION_CATEGORY_RESERVED")],
    )


@pytest.mark.requirement("WF-IHM-0050-A")
@pytest.mark.story("US-3970")
def test_a_code_a_role_and_a_category_share_is_read_by_the_kind_of_the_line_it_replaces(
    stage: Scene, tree: Tree, lines: Lines, costs: Costing
) -> None:
    # `Reference.named` : le code « ING » est celui d'un rôle et, ici, d'une catégorie ; sur une
    # ligne de main-d'œuvre il nomme le rôle, sur une ligne de matériel la catégorie, et pour une
    # ligne créée, qui n'a pas de genre, aucun des deux : refusé comme inconnu.
    with stage.database.transaction() as session:
        nature = session.scalars(select(CostType.id).where(CostType.code == "MAT")).one()
        draft = CostCategoryDraft("MAT-002", "Autre matériel", "ING", nature)
        shared_id = create_cost_category(session, draft, Act(None, utc_now())).cost_category_id
    study = tree.made("Étude")
    labour = lines.made(study, None, quantity="1", resource_role_id=str(costs.role), hours="1")
    goods = lines.made(study, None, **material(costs, "Câble"))
    rows = [["Rôle ou catégorie"], ["ING"]]
    shown = [("label", "Désignation"), ("resource_role", "Rôle")]
    for each in (labour["nodes"][0], goods["nodes"][0]):
        preview = replacing(tree, each, rows, shown)
        assert preview.status_code == 200, preview.text
        assert (preview.json()["accepted"], preview.json()["rejected"]) == (1, [])
        confirmed(tree, preview.json())
    written = {
        each["estimate_line"]["label"]: each["estimate_line"]
        for each in tree.items()
        if each["kind"] == "estimate_line"
    }
    assert written["Étude — Ingénieur"]["resource_role_id"] == str(costs.role)
    assert written["Câble"]["cost_category_id"] == str(shared_id)
    created = plan_of(tree, study, [["Rôle ou catégorie"], ["ING"]], grid="estimate")
    assert reasons(created) == [(1, "resource_role", "UNKNOWN_RESOURCE_ROLE")]


@pytest.mark.requirement("WF-IHM-0050-A")
@pytest.mark.story("US-3970")
@pytest.mark.usefixtures("costs")
def test_a_subproject_that_is_the_label_of_one_and_the_code_of_another_designates_none(
    stage: Scene, tree: Tree
) -> None:
    # Lu par son libellé puis par son code : « X » est le libellé de A et le code de B ; le service
    # ne choisit pas en silence, la cellule est refusée comme un sous-projet inconnu.
    for code, label in (("SP-A", "X"), ("X", "Autre")):
        created = tree.api.post(
            f"{PROJECTS}/{stage.project['project_id']}/subprojects",
            headers=stage.manager.headers,
            json={"code": code, "label": label},
        )
        assert created.status_code == 201, created.text
    study = tree.made("Étude")
    rows = [
        ["Désignation", "Rôle ou catégorie", "Sous-projet"],
        ["Câble", MATERIAL, "X"],
        ["Gaine", MATERIAL, "SP-A"],
    ]
    plan = plan_of(tree, study, rows, grid="estimate")
    assert (plan["accepted"], reasons(plan)) == (1, [(1, "subproject", "UNKNOWN_SUBPROJECT")])


@pytest.mark.requirement("WF-DEV-0050-A")
@pytest.mark.usefixtures("costs")
def test_the_cells_of_the_export_under_a_completed_task_are_refused_on_their_column(
    stage: Scene, tree: Tree
) -> None:
    # #1767 : la ligne créée sous une tâche terminée de la structure principale est refusée sur
    # chacune de ses cellules, « Rôle ou catégorie » sur la colonne du rôle.
    done = tree.made("Terminée")
    set_progress(stage, done["node_id"], "completed", tree.created_at.date())
    rows = [["Désignation", "Rôle ou catégorie", "Quantité"], ["Câble", MATERIAL, "1"]]
    plan = plan_of(tree, done, rows, grid="estimate")
    assert plan["accepted"] == 0
    assert reasons(plan) == [
        (1, "label", "STATE_FORBIDS_OPERATION"),
        (1, "resource_role", "STATE_FORBIDS_OPERATION"),
        (1, "quantity", "STATE_FORBIDS_OPERATION"),
    ]


@pytest.mark.requirement("WF-IHM-0050-A")
def test_the_headers_of_the_export_hold_in_replacing_on_a_line_that_exists(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # Les en-têtes valent en remplaçant : la ligne sous la ligne d'en-têtes écrit la ligne active,
    # « Montant », calculé, est écarté ; une cellule vide n'écrit rien.
    study = tree.made("Étude")
    line = lines.made(study, None, **material(costs, "Câble"))["nodes"][0]
    rows = [
        ["Désignation", "Quantité", "Montant", "Sous-projet"],
        ["Câble 2", "3", "999", ""],
    ]
    shown = [("label", "Libellé"), ("quantity", "Quantité")]
    answer = replacing(tree, line, rows, shown)
    assert answer.status_code == 200, answer.text
    plan = answer.json()
    assert plan["columns"] == [
        {"column": "label", "header": "Désignation"},
        {"column": "quantity", "header": "Quantité"},
        {"column": "base_amount", "header": "Montant", "ignored": "computed"},
        {"column": "subproject", "header": "Sous-projet"},
    ]
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (1, 0, [])
    confirmed(tree, plan)
    written = tree.node(line["node_id"])["estimate_line"]
    assert (written["label"], written["quantity"]) == ("Câble 2", "3")
    assert outline(tree) == ["Étude", "Câble 2"]


@pytest.mark.requirement("WF-IHM-0050-A")
@pytest.mark.story("US-3970")
def test_a_line_no_task_bears_is_refused_in_inserting_as_a_line_at_the_root_is(
    stage: Scene, tree: Tree, lines: Lines, costs: Costing
) -> None:
    # `_anchored` ne lève pas : une ligne qu'aucune tâche ne porte — que le service n'écrit pas, une
    # ligne de la table posée à la main — ne place rien ; chaque ligne du bloc est refusée par
    # `UNKNOWN_TASK`, comme `judge_line_creation` refuse une ligne à la racine.
    study = tree.made("Étude")
    line = lines.made(study, None, **material(costs, "Câble"))["nodes"][0]
    with stage.database.transaction() as session:
        session.execute(update(Node).where(Node.id == UUID(line["node_id"])).values(parent_id=None))
    plan = plan_of(tree, line, [["Désignation"], ["Gaine"]], grid="estimate")
    assert (plan["accepted"], plan["created"]) == (0, 0)
    assert reasons(plan) == [(1, None, "UNKNOWN_TASK")]
