# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric examples of what a branch shows of its base (US-4730c), without a base.

The own estimate of a risk (WF-RIS-0030) and a differential (WF-REV-0110) are read by one rule, the
union of the branch and of its base (``unite``), from
``fixtures/estimate/branch_base_values.json``: the finishes are those of the engine
(``schedule``), the amounts those of the pricing (``labour_base_amount``).

Each grid marks a node only by the values it shows, which is the front's part of the two sentences
(``frontend/src/components/grid/branch-marks.dom.test.tsx``). What it marks by is the core's, and
held here: a task pushed differs by values of its planning alone, a line carried by values of its
estimate alone, and the task that bears it by its amounts alone, cumulated from its lines
(``Amounts``), which the grid of the planning does not show. The two structures read on a database
are held by ``test_branch_reading.py``.
"""

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import UUID

import pytest

from waterfall.core.estimate.interface import UnitedNode, unite
from waterfall.core.estimate.pricing import labour_base_amount
from waterfall.core.planning.interface import Amounts
from waterfall.core.planning.scheduling import (
    Calendar,
    Duration,
    Structure,
    Task,
    UnitConstants,
    schedule,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from waterfall.core.estimate.interface import PlacedNode
    from waterfall.core.planning.scheduling import DurationUnit, WorkInstant

Example = dict[str, object]
CONSTANTS = UnitConstants(Decimal(8), Decimal(40), Decimal(20))
HOURS, REST = Decimal(8), Decimal(0)
WEEK = Calendar((HOURS, HOURS, HOURS, HOURS, HOURS, REST, REST))
RATE = Decimal("65.00")
PUSHED, BEARER, LINE = "Réalisation", "Étude", "Câblage"
AMOUNTS = ("base_amount", "budgeted_amount", "reestimated_amount")


def _instant(instant: WorkInstant) -> dict[str, str]:
    """Write an instant of work as a node does."""
    return {"date": instant.day.isoformat(), "hours": str(instant.hours)}


def _amounts_of(amounts: Amounts) -> dict[str, str]:
    """Write the three amounts a node counts, as its facet does."""
    written = (amounts.base, amounts.budgeted, amounts.reestimated)
    return {name: str(amount) for name, amount in zip(AMOUNTS, written, strict=True)}


def _structure(data: Example, side: str) -> list[UnitedNode[str]]:
    """Give a structure read whole: the task that bears the line, the line, the task pushed.

    ``side`` the project or the branch, whose nodes bear identifiers of their own, each of the
    lineage its label names.
    """
    entered = cast("dict[str, dict[str, str]]", data["task"])
    durations = {BEARER: entered["project"], PUSHED: entered[side]}
    tasks = tuple(
        Task(
            task_id=UUID(int=rank),
            parent_id=None,
            mode="automatic",
            duration=Duration(Decimal(each["value"]), cast("DurationUnit", each["unit"])),
            calendar=WEEK,
            start=None,
            finish=None,
        )
        for rank, each in enumerate(durations.values(), start=1)
    )
    start = date.fromisoformat(cast("str", data["planning_start"]))
    dated = schedule(Structure(tasks, (), start, CONSTANTS)).tasks
    hours = cast("dict[str, str]", data["line"])[side]
    amount = labour_base_amount(Decimal(1), Decimal(hours), RATE)
    # Without a reference, in the year of reference, the three amounts of the line are one.
    counted = Amounts(Decimal(hours), amount, amount, amount)
    # A task counts its lines, as a reading cumulates them: « Étude » bears the line.
    borne = {BEARER: Amounts() + counted, PUSHED: Amounts()}
    nodes: list[UnitedNode[str]] = []
    for task, (label, duration) in zip(tasks, durations.items(), strict=True):
        placed = dated[task.task_id]
        facet = {
            "label": label,
            "start": _instant(placed.start),
            "finish": _instant(placed.finish),
            "duration": duration,
            **_amounts_of(borne[label]),
        }
        nodes.append(UnitedNode(f"{side}-{label}", label, "task", None, (), {"task": facet}, None))
    bearer = f"{side}-{BEARER}"
    line = {"label": LINE, "bearing_task_node_id": bearer, "hours": hours, **_amounts_of(counted)}
    facets = {"estimate_line": line}
    nodes.insert(1, UnitedNode(f"{side}-{LINE}", LINE, "estimate_line", bearer, (), facets, None))
    return nodes


def _check(data: Example) -> None:
    """Check what a branch shows of the task pushed five days and of the line carried to 130."""
    base, branch = _structure(data, "project"), _structure(data, "branch")
    union = unite(base, branch, CONSTANTS)
    read: dict[str, PlacedNode[str]] = {
        union.nodes[each].lineage_id: union.placed(each) for each in union.order
    }
    dates = cast("dict[str, str]", data["task"])
    hours = cast("dict[str, str]", data["line"])

    pushed = read[PUSHED]
    now = union.nodes[pushed.node_id].values["task"]
    assert (pushed.difference, pushed.changes) == ("modified", ("dates", "duration"))
    assert now["finish"]["date"] == dates["branch_finish"]
    assert pushed.base is not None
    assert pushed.base["task.finish"]["date"] == dates["project_finish"]
    # No value of the estimate differs: nothing marks the task in the grid of the estimate.
    assert set(pushed.base) == {"task.finish", "task.duration"}

    carried = read[LINE]
    assert (carried.difference, carried.changes) == (
        "modified",
        ("budgeted_amount", "reestimated_amount", "other"),
    )
    assert union.nodes[carried.node_id].values["estimate_line"]["hours"] == hours["branch"]
    assert carried.base is not None
    assert carried.base["estimate_line.hours"] == hours["project"]
    assert set(carried.base) == {f"estimate_line.{name}" for name in ("hours", *AMOUNTS)}
    # Its task differs by its amounts alone, no date, duration nor progress: nothing the grid of the
    # planning shows marks it.
    bearer = read[BEARER]
    assert (bearer.difference, bearer.changes) == ("modified", ("other",))
    assert bearer.base is not None
    assert set(bearer.base) == {f"task.{name}" for name in AMOUNTS}


@pytest.mark.requirement("WF-RIS-0030-A")
def test_an_own_estimate_shows_the_finish_and_the_100_hours_of_the_main_structure(
    example: Callable[[str], Example],
) -> None:
    # « Dans le devis propre d'un risque, une tâche dont la fin est repoussée de cinq jours est
    # présentée modifiée dans la grille de planning, avec la date de fin de la structure principale,
    # et ne l'est pas dans la grille de devis ; une ligne portée de 100 à 130 heures est présentée
    # modifiée dans la grille de devis, avec les 100 heures de la structure principale, et sa tâche
    # ne l'est pas dans la grille de planning. »
    _check(example("WF-RIS-0030-A#16c960903e70"))


@pytest.mark.requirement("WF-REV-0110-A")
def test_a_differential_shows_the_finish_and_the_100_hours_of_its_base(
    example: Callable[[str], Example],
) -> None:
    # « Dans un différentiel, une tâche dont la fin est repoussée de cinq jours est présentée
    # modifiée dans la grille de planning, avec la date de fin de sa base, et ne l'est pas dans la
    # grille de devis ; une ligne portée de 100 à 130 heures est présentée modifiée dans la grille
    # de devis, avec les 100 heures de sa base, et sa tâche ne l'est pas dans la grille de
    # planning. »
    _check(example("WF-REV-0110-A#5fd32f978e68"))
