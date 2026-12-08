# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the grid of a paste shows, and what its plan tells of the columns (US-3950/L1).

The request of a block says what its grid shows (``PastePreview``): the service keeps it in the JSON
of its plan, without a table (EP-31, decision 10), and answers which column of the grid each column
of the block fills (``PastePlan``). A paste in the grid of the remaining to commit asks for
``remaining.write``, and sets its previous figures aside (US-4010); rows copied from a grid are
pasted in replacing as a block of a spreadsheet, and whole in inserting, which is
``test_paste_copying``'s (US-3990); the headers and the insertion are ``test_paste_inserting``'s
(US-3970).
"""

from typing import TYPE_CHECKING, Any
from uuid import uuid4

import paste_support
import pytest
from history_support import plans
from nodes_support import faults
from paste_support import apply, block, planned

from waterfall.core.planning.interface import CopiedRows, MatchedColumn, PasteShown, ShownColumn
from waterfall.core.planning.paste_columns import refuse_grid
from waterfall.core.planning.paste_matching import matched, told
from waterfall.platform.errors import ForbiddenError

if TYPE_CHECKING:
    from nodes_support import Tree
    from projects_support import Scene

stage, tree = paste_support.stage, paste_support.tree

SHOWN = PasteShown("replace", "estimate", "en", (ShownColumn("label", "Label"),))


def _preview(tree: Tree, sent: dict[str, Any]) -> Any:
    """Preview a request as it is sent; give the answer."""
    headers = tree.stage.manager.headers
    return tree.api.post(f"{tree.path}/nodes/paste-preview", headers=headers, json=sent)


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_plan_names_the_columns_of_the_facet_a_block_fills_and_reads_no_headers(
    tree: Tree,
) -> None:
    task = tree.made("Étude")
    plan = planned(tree, task, "label", [["Étude amont", "Relevés"], ["Synthèse"]])
    assert plan["accepted"] == 2
    assert plan["created"] == 1
    assert plan["headers"] is False
    assert plan["columns"] == [{"column": "label"}, {"column": "description"}]
    assert plan["dropped"] == {"links": 0, "provision_lines": 0}


@pytest.mark.requirement("WF-IHM-0050-A")
def test_the_plan_keeps_what_the_grid_showed_in_its_json(tree: Tree, stage: Scene) -> None:
    task = tree.made("Étude")
    sent = block(
        tree,
        task["node_id"],
        "duration",
        [["3 j"]],
        grid="planning",
        language="en",
        shown_columns=[
            {"column": "duration", "header": "Duration"},
            {"column": "label", "header": "Name"},
        ],
        target_rows=[task["node_id"]],
        partial_reading=True,
    )
    answer = _preview(tree, sent)
    assert answer.status_code == 200, answer.text
    [kept] = plans(stage)
    rows = kept.rows
    assert isinstance(rows, dict)
    assert {key: rows[key] for key in ("mode", "grid", "language", "headers", "source")} == {
        "mode": "replace",
        "grid": "planning",
        "language": "en",
        "headers": False,
        "source": None,
    }
    assert rows["columns"] == [{"column": "duration", "header": None, "ignored": None}]
    # The columns and the rows shown, and the reading, which a plan without them predates (#5614).
    assert rows["shown_columns"] == [
        {"column": "duration", "header": "Duration"},
        {"column": "label", "header": "Name"},
    ]
    assert (rows["target_rows"], rows["partial_reading"]) == ([task["node_id"]], True)


def _copied(tree: Tree, task: dict[str, Any]) -> dict[str, Any]:
    """Give the source of a task copied from the grid of its structure (``PasteSource``)."""
    return {
        "revision_id": tree.revision["revision_id"],
        "structure_id": tree.structure_id,
        "node_ids": [task["node_id"]],
    }


@pytest.mark.story("US-3990")
def test_rows_copied_from_a_grid_pasted_in_replacing_are_a_block_of_a_spreadsheet(
    tree: Tree, stage: Scene
) -> None:
    # « Collées en remplaçant, des lignes copiées d'une grille se comportent comme un bloc de
    # tableur » : their text writes the columns shown, the nodes they name copied nowhere.
    task = tree.made("Étude")
    plan = planned(tree, task, "label", [["Étude amont"]], source=_copied(tree, task))
    assert (plan["accepted"], plan["created"], plan["rejected"]) == (1, 0, [])
    assert plan["columns"] == [{"column": "label"}]
    [kept] = plans(stage)
    rows = kept.rows
    assert isinstance(rows, dict)
    assert rows["source"] == _copied(tree, task)
    answer = apply(tree, plan)
    assert answer.status_code == 200, answer.text
    assert tree.labels() == ["Étude amont"]


@pytest.mark.requirement("WF-IHM-0050-A")
def test_a_block_without_what_its_grid_shows_is_refused(tree: Tree) -> None:
    task = tree.made("Étude")
    sent = {"target_node_id": task["node_id"], "target_column": "label", "rows": [["x"]]}
    answer = _preview(tree, sent)
    pointers = {pointer for pointer, _, _ in faults(answer)}
    assert pointers == {"/mode", "/grid", "/language", "/shown_columns"}


@pytest.mark.requirement("WF-IHM-0050-A")
def test_the_columns_a_block_fills_are_as_many_as_its_widest_row() -> None:
    shown = PasteShown(
        "replace",
        "planning",
        "fr",
        tuple(ShownColumn(each, each) for each in ("label", "description", "duration")),
    )
    matching = matched(shown, "label", ("label", "description", "duration"), (("a",), ("b", "c")))
    assert matching.headers is False
    assert matching.columns == (MatchedColumn("label"), MatchedColumn("description"))
    assert (matching.dropped_links, matching.dropped_provisions) == (0, 0)


@pytest.mark.requirement("WF-IHM-0050-A")
def test_what_the_plan_keeps_names_the_rows_copied() -> None:
    revision, structure, node = uuid4(), uuid4(), uuid4()
    copied = CopiedRows(revision, structure, (node,))
    shown = PasteShown("insert", "planning", "fr", SHOWN.columns, source=copied)
    kept = told(shown, matched(shown, "label", ("label",), (("a",),)))
    assert kept["source"] == {
        "revision_id": str(revision),
        "structure_id": str(structure),
        "node_ids": [str(node)],
    }
    assert (kept["mode"], kept["grid"], kept["language"]) == ("insert", "planning", "fr")


@pytest.mark.story("US-4010")
def test_a_paste_in_the_remaining_to_commit_asks_for_its_write_and_no_other_grid_does() -> None:
    refuse_grid("remaining", ("remaining.write",))
    refuse_grid("estimate", ())
    refuse_grid("planning", ())
    with pytest.raises(ForbiddenError) as refused:
        refuse_grid("remaining", ("planning.write", "estimate.write"))
    assert refused.value.code == "PERMISSION_MISSING"
    assert refused.value.params == {"missing_permission": "remaining.write"}


@pytest.mark.story("US-4010")
def test_the_previous_figures_are_set_aside_as_computed_in_the_remaining_to_commit_alone() -> None:
    columns = (
        ShownColumn("previous_hours", "Heures précédentes"),
        ShownColumn("hours", "Heures"),
    )
    remaining = PasteShown("replace", "remaining", "fr", columns)
    spread = matched(remaining, "previous_hours", ("previous_hours", "hours"), (("1", "2"),))
    assert spread.columns == (
        MatchedColumn("previous_hours", ignored="computed"),
        MatchedColumn("hours"),
    )
    estimate = PasteShown("replace", "estimate", "fr", columns)
    kept = matched(estimate, "previous_hours", ("previous_hours", "hours"), (("1", "2"),))
    assert kept.columns[0] == MatchedColumn("previous_hours")
