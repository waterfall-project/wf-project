# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric example of the marks of the own estimate of a risk (US-4730/L2), without a base.

The own estimate read against the main structure it starts from: the union of the two trees, each
node marked (``unite``, WF-RIS-0030), from the fixture
``fixtures/estimate/own_estimate_marks.json``.
"""

from decimal import Decimal
from typing import TYPE_CHECKING, cast

import pytest

from waterfall.core.estimate.interface import UnitedNode, unite
from waterfall.core.planning.interface import UnitConstants

if TYPE_CHECKING:
    from collections.abc import Callable

Example = dict[str, object]
CONSTANTS = UnitConstants(Decimal(8), Decimal(40), Decimal(20))


def _structure(data: Example, prefix: str) -> list[UnitedNode[str]]:
    """Give the tasks of a structure and its line, in the order of the plan.

    Each node of the lineage its label names, of an identifier of its own in each structure.
    """
    line = cast("dict[str, str]", data["line"])
    nodes: list[UnitedNode[str]] = []
    for label in cast("list[str]", data["tasks"]):
        node_id = f"{prefix}-{label}"
        values = {"task": {"label": label}}
        nodes.append(UnitedNode(node_id, label, "task", None, (), values, None))
        if label == line["task"]:
            borne = line["label"]
            facet = {"estimate_line": {"label": borne, "hours": line["hours"]}}
            nodes.append(
                UnitedNode(f"{prefix}-{borne}", borne, "estimate_line", node_id, (), facet, None)
            )
    return nodes


@pytest.mark.requirement("WF-RIS-0030-A")
def test_a_task_added_a_line_from_100_to_130_hours_and_a_task_abandoned_are_marked_so(
    example: Callable[[str], Example],
) -> None:
    # « Dans le devis propre d'un risque, une tâche ajoutée après une tâche du projet, une ligne
    # existante portée de 100 à 130 heures et une tâche existante abandonnée sont présentées
    # ajoutée, modifiée et retirée ; la structure principale est inchangée. » The task that bears
    # the line is modified by its content; the one removed is put back at the place it had. That the
    # main structure is left as it was is held on the base, by
    # ``test_a_task_added_a_line_carried_to_130_hours_and_a_task_abandoned_read_so``.
    data = example("WF-RIS-0030-A#e3d0deb23d6b")
    main = _structure(cast("Example", data["main_structure"]), "main")
    own = _structure(cast("Example", data["own_estimate"]), "own")
    union = unite(main, own, CONSTANTS)
    placed = [union.placed(each) for each in union.order]
    assert [[union.nodes[each.node_id].lineage_id, each.difference] for each in placed] == (
        data["read"]
    )
    [line] = [each for each in placed if each.base]
    held = cast("dict[str, dict[str, str]]", data["main_structure"])["line"]["hours"]
    assert line.base == {"estimate_line.hours": held}
