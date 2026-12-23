# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric examples of the provision of a risk (US-4730), without a base.

The severity of a risk weighted by its probability, to the cent, never below nought (WF-RIS-0010),
as ``provision_of`` gives it to the register, the coverage and the provision line, from the fixture
``fixtures/risks/provisions.json``; the subproject its line counts under (``provision_line``) and
the task it passes to when its own is deleted (``provision_moves``), from
``fixtures/risks/provision_line.json``; the severity a risk occurred keeps in the next revision
(``evaluation_copied``), from ``fixtures/risks/occurred_severity.json`` (US-4730/L2).
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import UUID, uuid4

import pytest

from waterfall.core.estimate.costing import Basis
from waterfall.core.estimate.indicating import Row, total_amount
from waterfall.core.estimate.interface import IndicatorLine, Placement, remaining_of_lines
from waterfall.core.estimate.provisioning import ProvisionEntry, provision_line
from waterfall.core.estimate.remaining.comparing import summed_by_subproject
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.interface import (
    BearingTask,
    FacetCreation,
    IndicatorTask,
    WorkInstant,
    weekly_calendar,
)
from waterfall.core.planning.provisioning import first_left, provision_moves
from waterfall.core.planning.tables import Node, Task
from waterfall.core.planning.tree import Tree
from waterfall.core.revisions.interface import RevisionCopy
from waterfall.core.risks.commands import OCCURRED
from waterfall.core.risks.following import evaluation_copied
from waterfall.core.risks.reading import provision_of, recorded_severity
from waterfall.core.risks.tables import RiskEvaluation
from waterfall.platform.audit import Act

if TYPE_CHECKING:
    from collections.abc import Callable

    from sqlalchemy.orm import Session

Example = dict[str, object]
AT = datetime(2026, 3, 2, 9, tzinfo=UTC)
WEEK = (Decimal(8),) * 5 + (Decimal(0),) * 2
# The functions replayed read no session: none is given.
NO_SESSION = cast("Session", None)


def _provision(data: Example, name: str) -> tuple[Decimal, dict[str, str]]:
    risk = cast("dict[str, str]", data[name])
    probability = Decimal(cast("str", data["probability"]))
    return provision_of(Decimal(risk["severity"]), probability), risk


@pytest.mark.requirement("WF-RIS-0010-A")
def test_a_risk_of_severity_200_at_30_percent_bears_a_provision_of_60(
    example: Callable[[str], Example],
) -> None:
    # « Un risque de gravité 200 et de probabilité 30 % porte une provision de 60. »
    provision, risk = _provision(example("WF-RIS-0010-A#64f8dd73669b"), "risk")
    assert provision == Decimal(risk["provision"])


@pytest.mark.requirement("WF-RIS-0010-A")
def test_a_risk_of_severity_minus_100_at_the_same_probability_bears_no_provision(
    example: Callable[[str], Example],
) -> None:
    # « Un risque de gravité -100 et de même probabilité porte une provision nulle, et non de
    # -30. »
    provision, risk = _provision(example("WF-RIS-0010-A#7d120fa212cd"), "opportunity")
    assert provision == Decimal(risk["provision"])
    assert provision != Decimal(risk["refused"])


def _provision_borne(amount: Decimal, subproject_id: UUID | None) -> EstimateLine:
    """Give the provision line of a risk declared on a task of a week, on this subproject."""
    revision = uuid4()
    start, finish = WorkInstant(date(2026, 3, 2)), WorkInstant(date(2026, 3, 6), Decimal(8))
    bearer = BearingTask(
        uuid4(), revision, "Étude", start, finish, WEEK, "not_started", is_main=True
    )
    entry = ProvisionEntry("Retard", uuid4(), subproject_id, amount)
    creation = FacetCreation(NO_SESSION, uuid4(), revision, uuid4(), bearer, entry, Act(None, AT))
    basis = Basis(revision, 2026, Decimal("0.02"), has_reference=False, activity_id=None)
    return provision_line(creation, entry, basis)


def _on_task(line: EstimateLine, task: UUID, *, is_provision: bool) -> IndicatorLine:
    """Give a line as the indicators read it, on a task of a week."""
    start, finish = WorkInstant(date(2026, 3, 2)), WorkInstant(date(2026, 3, 6), Decimal(8))
    held = Placement(weekly_calendar(WEEK), start, finish)
    amount = line.reestimated_amount
    return IndicatorLine(
        line.node_id,
        task,
        task,
        None,
        line.subproject_id,
        amount,
        amount,
        0,
        held,
        is_provision=is_provision,
    )


def _not_started(node_id: UUID) -> IndicatorTask:
    """Give a task of a week not started, as the indicators read it."""
    start, finish = WorkInstant(date(2026, 3, 2)), WorkInstant(date(2026, 3, 6), Decimal(8))
    return IndicatorTask(
        node_id,
        node_id,
        "Étude",
        None,
        is_summary=False,
        is_milestone=False,
        progress="not_started",
        started_on=None,
        completed_on=None,
        start=start,
        finish=finish,
        calendar_hours=WEEK,
        origin_risk_id=None,
    )


@pytest.mark.requirement("WF-RIS-0010-A")
def test_a_risk_declared_on_s2_bears_its_provision_in_the_remaining_of_s2_and_out_of_any_without(
    example: Callable[[str], Example],
) -> None:
    # « Un risque déclaré sur le sous-projet S2 porte sa provision au reste à engager de S2 ; sans
    # sous-projet désigné, elle compte hors sous-projet. »
    data = example("WF-RIS-0010-A#43948c17123a")
    case = cast("dict[str, object]", data["subproject"])
    amount = provision_of(
        Decimal(cast("str", data["severity"])), Decimal(cast("str", case["probability"]))
    )
    s2 = uuid4()
    project = EstimateLine(
        node_id=uuid4(),
        subproject_id=None,
        reestimated_amount=Decimal(cast("str", data["project_line"])),
    )
    for subproject_id, expected in ((s2, "remaining_designated"), (None, "remaining_without")):
        provision = _provision_borne(amount, subproject_id)
        lines = [project, provision]
        task = _not_started(uuid4())
        read = [_on_task(each, task.node_id, is_provision=each is provision) for each in lines]
        by_line = remaining_of_lines([task], read).by_line
        assert summed_by_subproject(lines, by_line) == {
            str(s2) if key == "S2" else key: Decimal(value)
            for key, value in cast("dict[str, str]", case[expected]).items()
        }


def _node(parent: Node | None, kind: str, rank: int) -> Node:
    """Give a node of the main structure under another, or of the first level."""
    return Node(id=uuid4(), kind=kind, parent_id=None if parent is None else parent.id, rank=rank)


@pytest.mark.requirement("WF-RIS-0010-A")
def test_the_deletion_of_the_task_bearing_a_provision_of_40_leaves_the_estimate_unchanged(
    example: Callable[[str], Example],
) -> None:
    # « La suppression de la tâche qui porte une provision de 40 laisse le devis inchangé, la
    # provision étant passée sur la tâche parente. » The estimate counts the lines the tree
    # reaches: a line left under the task deleted would leave it. That the deletion writes the move
    # is held on the base, by
    # ``test_the_deletion_of_the_task_bearing_a_provision_of_40_passes_it_to_the_parent_task``
    # (``backend/tests/test_risk_provisions.py``).
    data = example("WF-RIS-0010-A#bd03f92aacb4")
    case = cast("dict[str, str]", data["deletion"])
    provision = provision_of(Decimal(cast("str", data["severity"])), Decimal(case["probability"]))
    assert provision == Decimal(case["provision"])
    # A task before the parent, which the provision would go to if its own were of the first level.
    first, parent = _node(None, "task", 1), _node(None, "task", 2)
    child = _node(parent, "task", 1)
    line, borne = _node(first, "estimate_line", 1), _node(child, "estimate_line", 1)
    amounts = {line.id: Decimal(cast("str", data["project_line"])), borne.id: provision}
    tree = Tree(
        {each.id: each for each in (first, parent, child, line, borne)},
        {each.id: Task() for each in (first, parent, child)},
        provisions=frozenset({borne.id}),
    )

    def estimate(read: Tree) -> Decimal | None:
        held = [each for each in read.order if each in amounts]
        rows = [Row(each, UUID(int=2), None, amounts[each], is_labour=False) for each in held]
        return total_amount(rows, {}).value

    assert estimate(tree) == Decimal(case["estimate"])
    gone = list(tree.subtree(child.id))
    moves = provision_moves(tree, gone, first_left(tree, gone))
    assert moves == {borne.id: parent.id}
    # The line moved, then the task deleted, as the deletion writes them.
    for each, task in moves.items():
        tree.nodes[each].parent_id = task
    nodes = {key: each for key, each in tree.nodes.items() if key not in gone or key in moves}
    tasks = {key: each for key, each in tree.tasks.items() if key not in gone}
    assert estimate(tree.with_nodes(nodes, tasks)) == Decimal(case["estimate"])


@pytest.mark.requirement("WF-RIS-0010-A")
def test_a_risk_occurred_of_an_own_estimate_of_200_keeps_a_severity_of_200_in_the_next_revision(
    example: Callable[[str], Example],
) -> None:
    # « Un risque survenu dont le devis propre totalisait 200 présente une gravité de 200 dans la
    # révision suivante, qui ne reprend pas ce devis. » The severity recorded is left at nought: it
    # is the cost at occurrence that is read. That the own estimate is not taken up, its structure
    # copied empty, is held on the base, by
    # ``test_an_occurred_risk_of_an_own_estimate_of_200_has_a_severity_of_200_in_the_next_revision``
    # (``test_risk_occurrence.py``).
    data = example("WF-RIS-0010-A#69846466edd4")
    project, source, target, own = (uuid4() for _ in range(4))
    occurred = RiskEvaluation(
        project_id=project,
        risk_id=uuid4(),
        revision_id=source,
        probability=Decimal(cast("str", data["probability"])),
        state=OCCURRED,
        structure_id=own,
        provision_node_id=None,
        occurrence_cost=Decimal(cast("str", data["own_estimate"])),
        severity=Decimal(0),
    )
    copy = RevisionCopy(NO_SESSION, project, source, target, AT, None, {})
    empty = uuid4()
    following = evaluation_copied(occurred, copy, empty, None)
    assert (following.revision_id, following.structure_id) == (target, empty)
    assert (following.risk_id, following.state) == (occurred.risk_id, OCCURRED)
    assert recorded_severity(following) == Decimal(cast("str", data["severity"]))
