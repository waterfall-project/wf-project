# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A block pasted in replacing follows what its grid shows: its columns, its rows (US-3950/L2).

The service builds the plan of a block on the columns the request says shown, in their order on the
screen, and on the rows it says shown from the active row, in the order shown — never on the order
of ``NodeColumn`` nor on that of the plan (#200, #3339). A row past the rows shown creates a node at
the end of the structure, unless the reading is partial; a column no write of a paste carries is
set aside and named; a plan kept before the contract 1.2.0 is refused at its confirmation (#5614).
Every answer is checked against the contract, on the main structure of the current revision of a
project its manager made (``nodes_support``), its categories rated (``estimate_support``).
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID, uuid4

import paste_support
import pytest
from estimate_support import Costing, Lines, costing
from history_support import counter, plans, put_column
from nodes_support import refusal
from paste_support import apply, block

from waterfall.core.history.tables import PastePlan
from waterfall.core.planning.entries import FIELD_NOT_ACCEPTED
from waterfall.core.planning.paste_cells import CellFault, read_cell

if TYPE_CHECKING:
    from nodes_support import Tree
    from projects_support import Scene

stage, tree = paste_support.stage, paste_support.tree
MATERIAL = "Matériel électrique"


@pytest.fixture
def costs(stage: Scene) -> Costing:
    """Give the categories and the role the lines of the scene name, rated for the year."""
    return costing(stage.database)


@pytest.fixture
def lines(tree: Tree) -> Lines:
    """Give the lines of the main structure."""
    return Lines(tree)


@dataclass(frozen=True, slots=True)
class Shown:
    """What a grid shows: its columns in their order, its rows from the active one, its reading."""

    columns: list[str]
    rows: list[dict[str, Any]]
    partial: bool = False


def shown_preview(
    tree: Tree, target: dict[str, Any], column: str, rows: list[list[str]], shown: Shown
) -> Any:
    """Preview a block on a cell, its grid showing what ``shown`` says; give the answer."""
    sent = block(
        tree,
        target["node_id"],
        column,
        rows,
        shown_columns=[{"column": each, "header": each.capitalize()} for each in shown.columns],
        target_rows=[each["node_id"] for each in shown.rows],
        partial_reading=shown.partial,
    )
    headers = tree.stage.manager.headers
    return tree.api.post(f"{tree.path}/nodes/paste-preview", headers=headers, json=sent)


def shown_plan(
    tree: Tree, target: dict[str, Any], column: str, rows: list[list[str]], shown: Shown
) -> dict[str, Any]:
    """Preview a block that must be previewed against what its grid shows; give the plan."""
    answer = shown_preview(tree, target, column, rows, shown)
    assert answer.status_code == 200, answer.text
    return answer.json()


def confirmed(tree: Tree, plan: dict[str, Any]) -> dict[str, Any]:
    """Confirm a plan that must be confirmed; give what is answered."""
    answer = apply(tree, plan)
    assert answer.status_code == 200, answer.text
    return answer.json()


def reasons(plan: dict[str, Any]) -> list[tuple[int, str | None, str]]:
    """Give the refusals of a plan: the row, the column if there is one, the code."""
    return [(each["row"], each.get("column"), each["code"]) for each in plan["rejected"]]


def task_of(tree: Tree, node: dict[str, Any]) -> dict[str, Any]:
    """Read the facet of a task as the structure gives it."""
    return tree.node(node["node_id"])["task"]


def line_labels(tree: Tree) -> list[str]:
    """Read the labels of the estimate lines of the structure, in the order of the plan."""
    return [each["estimate_line"]["label"] for each in tree.items() if each["kind"] != "task"]


def material(costs: Costing, label: str) -> dict[str, Any]:
    """Give a line of material, of one unit at 350.00."""
    held = {"quantity": "1", "cost_category_id": str(costs.material), "unit_disbursement": "350.00"}
    return {**held, "label": label}


def tasks(tree: Tree, *labels: str) -> list[dict[str, Any]]:
    """Create tasks at the root, in their order; give their nodes."""
    return [tree.made(label) for label in labels]


# --- The columns shown ---------------------------------------------------------------------------


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_block_without_headers_follows_the_columns_shown_in_their_order_on_the_screen(
    tree: Tree,
) -> None:
    # Vérif : « Un bloc sans en-têtes suit les colonnes affichées. » : the mode hidden, the
    # description moved after the duration; the order of ``NodeColumn`` would have put the
    # description second and the mode third.
    [study] = tasks(tree, "Étude")
    shown = Shown(["label", "duration", "description"], [study])
    plan = shown_plan(tree, study, "label", [["Étude amont", "3", "Relevés"]], shown)
    assert plan["columns"] == [
        {"column": "label"},
        {"column": "duration"},
        {"column": "description"},
    ]
    assert (plan["accepted"], plan["created"], plan["rejected"], plan["headers"]) == (
        1,
        0,
        [],
        False,
    )
    confirmed(tree, plan)
    read = task_of(tree, study)
    assert (read["label"], read["description"]) == ("Étude amont", "Relevés")
    assert read["duration"] == {"value": "3", "unit": "d"}
    # The hidden column is never filled.
    assert read["scheduling_mode"] == "automatic"


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_block_wider_than_the_columns_shown_from_the_active_cell_is_refused(
    tree: Tree, stage: Scene
) -> None:
    # Vérif : « Un collage plus large que la grille est refusé en le disant. » : the width is that
    # of the columns shown from the active cell — two from the duration here, whatever the facet
    # bears after it; a column the grid does not show is no active cell. Nothing is kept.
    [study] = tasks(tree, "Étude")
    shown = Shown(["label", "duration", "description"], [study])
    wide = shown_preview(tree, study, "duration", [["3", "Relevés", "x"]], shown)
    assert refusal(wide) == (422, "PASTE_TOO_WIDE", {"max_columns": 2})
    hidden = shown_preview(tree, study, "start", [["2026-06-01"]], shown)
    assert hidden.status_code == 422, hidden.text
    assert [(each["pointer"], each["code"]) for each in hidden.json()["fields"]] == [
        ("/target_column", "FIELD_NOT_ACCEPTED")
    ]
    assert plans(stage) == []
    assert shown_preview(tree, study, "duration", [["3", "Relevés"]], shown).status_code == 200


@pytest.mark.story("US-3950")
def test_a_column_the_paste_does_not_carry_is_set_aside_and_named_without_refusing_its_row(
    tree: Tree,
) -> None:
    # « une colonne que le collage ne porte pas — les prédécesseurs, les dates de démarrage et de
    # fin réelles — est ignorée et nommée à l'aperçu, sans refuser la ligne » ; a column computed
    # for every row, the total float, too, without headers as with them (#5755).
    [study, works] = tasks(tree, "Étude", "Travaux")
    columns = ["label", "predecessors", "started_on", "completed_on", "duration", "total_float"]
    block_rows = [
        ["Étude 2", "1", "2026-06-01", "2026-06-02", "2"],
        ["Travaux 2", "", "", "", "", "4"],
    ]
    plan = shown_plan(tree, study, "label", block_rows, Shown(columns, [study, works]))
    assert plan["columns"] == [
        {"column": "label"},
        {"column": "predecessors", "ignored": "not_carried"},
        {"column": "started_on", "ignored": "not_carried"},
        {"column": "completed_on", "ignored": "not_carried"},
        {"column": "duration"},
        {"column": "total_float", "ignored": "computed"},
    ]
    assert (plan["accepted"], reasons(plan)) == (2, [])
    body = confirmed(tree, plan)
    assert reasons(body) == reasons(plan)
    read = tree.node(study["node_id"])
    assert (read["task"]["label"], read["task"]["duration"]) == (
        "Étude 2",
        {"value": "2", "unit": "d"},
    )
    assert (read["predecessors"], read["task"]["started_on"], read["task"]["completed_on"]) == (
        [],
        None,
        None,
    )
    assert task_of(tree, works)["label"] == "Travaux 2"


@pytest.mark.requirement("WF-IHM-0050-A")
def test_the_refusals_of_a_row_follow_the_columns_of_the_block_not_those_of_the_contract(
    tree: Tree,
) -> None:
    # The refusals are in the order of the rows, then of the columns of the block: the duration
    # shown before the mode is refused before it, which ``NodeColumn`` puts after.
    [study] = tasks(tree, "Étude")
    shown = Shown(["label", "duration", "scheduling_mode"], [study])
    plan = shown_plan(tree, study, "label", [["Étude 2", "dix", "parfois"]], shown)
    assert reasons(plan) == [
        (0, "duration", "NUMBER_INVALID"),
        (0, "scheduling_mode", "VALIDATION_FAILED"),
    ]


# --- The rows shown ------------------------------------------------------------------------------


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_block_that_holds_in_the_rows_shown_writes_from_the_active_row_and_creates_none(
    tree: Tree,
) -> None:
    # Vérif : « Un bloc collé en remplaçant qui tient dans les lignes sous la ligne active écrit
    # leurs valeurs, et n'en crée aucune ; s'il dépasse la dernière ligne, il crée une ligne pour
    # chaque ligne en trop. » : here, a block that holds in the rows shown under it.
    first, second, third = tasks(tree, "Étude", "Travaux", "Essais")
    plan = shown_plan(
        tree, second, "label", [["Travaux 2"], ["Essais 2"]], Shown(["label"], [second, third])
    )
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (2, 0, [])
    body = confirmed(tree, plan)
    assert [each["node_id"] for each in body["nodes"]] == [second["node_id"], third["node_id"]]
    assert tree.labels() == ["Étude", "Travaux 2", "Essais 2"]
    assert task_of(tree, first)["label"] == "Étude"


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_block_of_three_rows_and_four_columns_is_told_before_and_written_after_confirmation(
    tree: Tree,
) -> None:
    # Vérif : « Un bloc de trois lignes et quatre colonnes collé depuis un tableur produit un compte
    # rendu avant écriture, puis les trois lignes attendues après confirmation. » — under the
    # contract 1.2.0: the four columns as the grid shows them, the three rows it shows.
    rows = tasks(tree, "Étude", "Travaux", "Essais")
    columns = ["label", "description", "scheduling_mode", "duration"]
    block_rows = [
        ["Étude 2", "Amont", "automatic", "2"],
        ["Travaux 2", "Chantier", "automatic", "5"],
        ["Essais 2", "Recette", "automatic", "1"],
    ]
    before = (counter(tree), tree.items())
    plan = shown_plan(tree, rows[0], "label", block_rows, Shown(columns, rows))
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (3, 0, [])
    assert [each["column"] for each in plan["columns"]] == columns
    assert (counter(tree), tree.items()) == before
    confirmed(tree, plan)
    read = [task_of(tree, each) for each in rows]
    assert [(each["label"], each["description"]) for each in read] == [
        ("Étude 2", "Amont"),
        ("Travaux 2", "Chantier"),
        ("Essais 2", "Recette"),
    ]
    assert [each["duration"]["value"] for each in read] == ["2", "5", "1"]
    assert counter(tree) == before[0] + 1


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_block_whose_cell_names_an_unknown_category_signals_its_row_and_writes_the_others(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # Vérif : « Un bloc dont une cellule porte une catégorie inconnue signale cette ligne ;
    # confirmé, il écrit les autres lignes et non celle-ci ; abandonné, il ne modifie aucune
    # ligne. » — under the contract 1.2.0, the quantity shown before the category.
    [study] = tasks(tree, "Étude")
    nodes = [
        lines.made(study, None, **material(costs, label))["nodes"][0]
        for label in ("Un", "Deux", "Trois")
    ]
    shown = Shown(["label", "quantity", "cost_category"], nodes)
    block_rows = [
        ["Un bis", "2", MATERIAL],
        ["Deux bis", "1", "Essais"],
        ["Trois bis", "3", MATERIAL],
    ]
    plan = shown_plan(tree, nodes[0], "label", block_rows, shown)
    assert (plan["accepted"], reasons(plan)) == (2, [(1, "cost_category", "UNKNOWN_COST_CATEGORY")])
    # Abandoned — never confirmed —, the plan has modified no line.
    assert line_labels(tree) == ["Un", "Deux", "Trois"]
    body = confirmed(tree, plan)
    assert reasons(body) == reasons(plan)
    assert line_labels(tree) == ["Un bis", "Deux", "Trois bis"]
    quantities = [
        each["estimate_line"]["quantity"] for each in tree.items() if each["kind"] != "task"
    ]
    assert quantities == ["2", "1", "3"]


@pytest.mark.story("US-3950")
def test_a_block_pasted_in_the_planning_renames_the_tasks_shown_and_writes_no_line_of_estimate(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # #3339 (B5, FGR-01) : « dans le planning d'un projet chiffré, la tâche 1 porte trois lignes de
    # devis et précède la tâche 2 ; une colonne de deux libellés collée sur le libellé de la tâche 1
    # renomme les tâches 1 et 2, et aucune ligne de devis n'est écrite. »
    first, second = tasks(tree, "Tâche 1", "Tâche 2")
    for label in ("Câbles", "Gaines", "Armoire"):
        lines.made(first, None, **material(costs, label))
    before = line_labels(tree)
    shown = Shown(["label", "duration"], [first, second])
    plan = shown_plan(tree, first, "label", [["Tâche 1 bis"], ["Tâche 2 bis"]], shown)
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (2, 0, [])
    body = confirmed(tree, plan)
    assert {each["node_id"] for each in body["nodes"]} == {first["node_id"], second["node_id"]}
    assert (task_of(tree, first)["label"], task_of(tree, second)["label"]) == (
        "Tâche 1 bis",
        "Tâche 2 bis",
    )
    assert line_labels(tree) == before == ["Câbles", "Gaines", "Armoire"]


@pytest.mark.story("US-3950")
def test_a_block_pasted_from_the_last_task_creates_past_it_and_writes_none_of_its_lines(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # #3339, « Même effet depuis la dernière tâche, où l'on attend des créations » : the line under
    # the last task is not shown in the planning, and the second row creates a task instead of
    # writing it.
    [last] = tasks(tree, "Tâche 1")
    lines.made(last, None, **material(costs, "Câbles"))
    plan = shown_plan(tree, last, "label", [["Tâche 1 bis"], ["Tâche 2"]], Shown(["label"], [last]))
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (2, 1, [])
    confirmed(tree, plan)
    assert line_labels(tree) == ["Câbles"]
    made = [each for each in tree.items() if each["kind"] == "task"]
    assert [each["task"]["label"] for each in made] == ["Tâche 1 bis", "Tâche 2"]
    # #5634: the task created, past the line of the last task, is its sibling, not its subtask.
    assert [each["parent_id"] for each in made] == [None, None]


@pytest.mark.story("US-3950")
def test_a_block_pasted_from_a_last_task_that_is_a_subtask_creates_its_sibling(
    tree: Tree, lines: Lines, costs: Costing
) -> None:
    # #5634: the last task in the order of the plan is a subtask bearing a line of estimate, where
    # « the last task », « the last node » and « the last task of the first level » differ: the task
    # created past the rows shown is its sibling, under the same parent, and it stays a leaf.
    [parent] = tasks(tree, "Phase")
    last = tree.made("Tâche 1", parent_id=parent["node_id"])
    lines.made(last, None, **material(costs, "Câbles"))
    plan = shown_plan(tree, last, "label", [["Tâche 1 bis"], ["Tâche 2"]], Shown(["label"], [last]))
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (2, 1, [])
    confirmed(tree, plan)
    assert line_labels(tree) == ["Câbles"]
    made = {each["task"]["label"]: each for each in tree.items() if each["kind"] == "task"}
    assert made["Tâche 2"]["parent_id"] == parent["node_id"] == made["Tâche 1 bis"]["parent_id"]
    assert not made["Tâche 1 bis"]["task"]["is_summary"]
    assert not made["Tâche 2"]["task"]["is_summary"]


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_row_the_grid_does_not_show_between_two_shown_ones_is_never_written(
    tree: Tree,
) -> None:
    # « une ligne que la grille ne montre pas — d'un autre genre, repliée, écartée par une
    # recherche ou un filtre — n'est jamais écrite » : the second task, set aside by a filter, is
    # skipped; the rows of the block write the first and the third.
    first, second, third = tasks(tree, "Étude", "Travaux", "Essais")
    shown = Shown(["label"], [first, third], partial=True)
    plan = shown_plan(tree, first, "label", [["Étude 2"], ["Essais 2"]], shown)
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (2, 0, [])
    confirmed(tree, plan)
    assert tree.labels() == ["Étude 2", "Travaux", "Essais 2"]
    assert task_of(tree, second)["label"] == "Travaux"


@pytest.mark.story("US-3950")
def test_under_a_sort_a_block_writes_the_rows_shown_in_the_order_shown(tree: Tree) -> None:
    # « Sous un tri, une recherche ou un filtre, le bloc écrit les lignes montrées, dans l'ordre
    # montré, au lieu d'être refusé en entier. »
    first, second, third = tasks(tree, "Étude", "Travaux", "Essais")
    shown = Shown(["label"], [third, first, second], partial=True)
    block_rows = [["C"], ["A"], ["B"]]
    plan = shown_plan(tree, third, "label", block_rows, shown)
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (3, 0, [])
    confirmed(tree, plan)
    assert [task_of(tree, each)["label"] for each in (first, second, third)] == ["A", "B", "C"]


# --- Past the rows shown -------------------------------------------------------------------------


@pytest.mark.story("US-3950")
def test_a_block_taller_than_the_rows_shown_creates_at_the_end_of_the_structure(
    tree: Tree,
) -> None:
    # « Un bloc plus haut que les lignes montrées sous la ligne active crée, pour chaque ligne en
    # trop, une ligne à la fin de la structure, du genre de la ligne visée [...], et l'aperçu les
    # compte comme créées. » : two rows shown, four rows pasted, two tasks created after the last.
    first, second = tasks(tree, "Étude", "Travaux")
    block_rows = [["Étude 2"], ["Travaux 2"], ["Essais"], ["Recette"]]
    plan = shown_plan(tree, first, "label", block_rows, Shown(["label"], [first, second]))
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (4, 2, [])
    body = confirmed(tree, plan)
    assert len(body["nodes"]) == 4
    assert tree.labels() == ["Étude 2", "Travaux 2", "Essais", "Recette"]
    assert all(each["kind"] == "task" for each in tree.items())


@pytest.mark.story("US-3950")
def test_under_a_partial_reading_each_row_past_the_rows_shown_is_refused_and_the_others_written(
    tree: Tree,
) -> None:
    # « Sous un tri, une recherche ou un filtre, où la fin de la structure n'est pas à l'écran, ces
    # lignes en trop sont refusées une à une, avec leur motif, et les autres s'écrivent. »
    first, second, third = tasks(tree, "Étude", "Travaux", "Essais")
    block_rows = [["Essais 2"], ["Étude 2"], ["Créée"], [""], ["Créée aussi"]]
    shown = Shown(["label"], [third, first], partial=True)
    plan = shown_plan(tree, third, "label", block_rows, shown)
    assert (plan["accepted"], plan["created"]) == (2, 0)
    assert plan["rejected"] == [
        {"row": 2, "code": "PASTE_ROW_NOT_SHOWN"},
        {"row": 4, "code": "PASTE_ROW_NOT_SHOWN"},
    ]
    body = confirmed(tree, plan)
    assert body["rejected"] == plan["rejected"]
    assert tree.labels() == ["Étude 2", "Travaux", "Essais 2"]
    assert task_of(tree, second)["label"] == "Travaux"


@pytest.mark.story("US-3950")
def test_a_row_named_twice_among_the_rows_shown_is_written_once(tree: Tree) -> None:
    # A node named twice is one row: the block does not write it twice. The third row of the
    # block, past the two rows shown, creates a node at the end of the structure.
    first, second = tasks(tree, "Étude", "Travaux")
    shown = Shown(["label"], [first, second, second])
    plan = shown_plan(tree, first, "label", [["A"], ["B"], ["C"]], shown)
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (3, 1, [])
    confirmed(tree, plan)
    assert tree.labels() == ["A", "B", "C"]


@pytest.mark.story("US-3950")
@pytest.mark.parametrize("column", ["started_on", "completed_on", "predecessors"])
def test_a_cell_of_a_column_the_paste_does_not_carry_is_not_read(column: str) -> None:
    assert read_cell(cast("Any", column), "1", "d", {}) == CellFault(FIELD_NOT_ACCEPTED, {})


# --- What the request names ----------------------------------------------------------------------


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_row_shown_the_structure_does_not_hold_is_unknown_and_nothing_is_kept(
    tree: Tree, stage: Scene
) -> None:
    [study] = tasks(tree, "Étude")
    ghost = {"node_id": str(uuid4())}
    answer = shown_preview(
        tree, study, "label", [["Étude 2"], ["x"]], Shown(["label"], [study, ghost])
    )
    assert refusal(answer)[:2] == (404, "NOT_FOUND")
    assert plans(stage) == []


@pytest.mark.requirement("WF-IHM-0050-A")
def test_the_active_row_is_written_first_whatever_the_rows_shown_name(tree: Tree) -> None:
    # The active row is shown by definition: the first row of the block writes it, the rows shown
    # that follow it the next rows, and naming it again changes nothing.
    first, second = tasks(tree, "Étude", "Travaux")
    for shown in ([second], [first, second], []):
        plan = shown_plan(
            tree, first, "label", [["Étude 2"], ["Travaux 2"]], Shown(["label"], shown)
        )
        assert (plan["accepted"], plan["created"]) == (2, 0 if shown else 1), shown


# --- A plan kept before the contract 1.2.0 -------------------------------------------------------


@pytest.mark.requirement("WF-IHM-0050-A")
@pytest.mark.parametrize(
    "forgotten",
    [
        ("mode", "grid", "language", "shown_columns", "target_rows", "partial_reading", "source"),
        ("shown_columns", "target_rows", "partial_reading"),
        ("partial_reading",),
        ("columns",),
        ("rows",),
        ("rejected",),
    ],
)
def test_a_plan_kept_before_it_said_what_its_grid_showed_is_refused_at_its_confirmation(
    tree: Tree, stage: Scene, forgotten: tuple[str, ...]
) -> None:
    # « Un plan vit une heure : ceux d'avant la livraison sont refusés à leur confirmation, sans
    # conversion » (EP-31, decision 10; #5614): a plan whose JSON does not say what the grid showed
    # answers as a plan past its hour, 404, and nothing is written.
    [study] = tasks(tree, "Étude")
    plan = shown_plan(tree, study, "label", [["Étude 2"]], Shown(["label"], [study]))
    [kept] = plans(stage)
    rows = cast("dict[str, object]", kept.rows)
    assert set(forgotten) <= set(rows)
    older = {key: value for key, value in rows.items() if key not in forgotten}
    put_column(stage, PastePlan, UUID(plan["paste_id"]), rows=older)
    before = (counter(tree), tree.items())
    assert refusal(apply(tree, plan))[:2] == (404, "NOT_FOUND")
    assert (counter(tree), tree.items()) == before
