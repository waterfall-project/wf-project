# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric examples of the occurrence of a risk (US-4730/L3), without a base.

The own estimate merged in the mode of an occurrence (WF-RIS-0060): the lines it adds
(``created_line``), those it designates (``current_entry``), the tasks it abandons
(``complete_kept``) and the earned value they bring (``earned_by``), from the fixture
``fixtures/risks/occurrence_merge.json``. The structures are in memory (``structures_support``).
"""

from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import uuid4

import pytest
from structures_support import DAY, Structure, merge, merge_found

from waterfall.core.estimate.interface import remaining_of_lines
from waterfall.core.estimate.remaining.comparing import budgets_of
from waterfall.core.planning.merging import completed_named
from waterfall.core.risks.occurring import earned_by
from waterfall.core.risks.reading import provision_of

if TYPE_CHECKING:
    from collections.abc import Callable

Example = dict[str, object]


def _project(data: Example) -> Structure:
    """Give the main structure of a project of one task the risk leaves, with its line."""
    main = Structure()
    amount = cast("str", data["other_task"])
    main.line(main.task("Étude"), "Plans", disbursement=amount, budgeted=amount)
    return main


def _remaining(structure: Structure) -> Decimal:
    return remaining_of_lines(structure.indicator_tasks(), structure.indicator_lines()).total


@pytest.mark.requirement("WF-RIS-0060-A")
def test_the_two_lines_of_120_and_80_of_a_risk_occurred_are_budgeted_nought_and_reestimated_so(
    example: Callable[[str], Example],
) -> None:
    # « Après déclaration de survenance d'un risque dont le devis propre porte deux lignes de 120 et
    # 80, ces lignes figurent dans la structure principale de la révision en cours avec des montants
    # budgétés nuls et des montants réestimés de 120 et 80 ; la ligne de provision a disparu ; le
    # budget de référence et la révision de référence sont inchangés ; le reste à engager a augmenté
    # de 200 moins la provision retirée ; la terminaison de ces tâches n'acquiert aucune valeur. »
    # The provision line is taken away here, as the occurrence does after the merge. That it does,
    # and that the reference is the same revision, is held on the base, by
    # ``test_the_occurrence_merges_the_own_estimate_removes_the_provision_and_marks_nothing``
    # (``test_risk_occurrence.py``).
    whole = example("WF-RIS-0060-A#474d7bce167a")
    data = cast("Example", whole["added"])
    main = _project(whole)
    [study] = main.tasks
    own = main.copied()
    amounts = cast("list[str]", data["lines"])
    for label, amount in zip(("Diagnostic", "Reprise"), amounts, strict=True):
        own.line(own.task(label), label, disbursement=amount)
    severity, probability = (
        Decimal(cast("str", data[name])) for name in ("severity", "probability")
    )
    provision = main.provision(study, provision_of(severity, probability))
    before, held = _remaining(main), set(main.lines)
    budget = budgets_of(list(main.lines.values()), main.provisions)
    merge(main, own, uuid4())
    main.remove(provision.node_id)
    added = [line for node, line in main.lines.items() if node not in held]
    assert [[each.budgeted_amount, each.reestimated_amount] for each in added] == [
        [Decimal(value) for value in each] for each in cast("list[list[str]]", data["written"])
    ]
    after = budgets_of(list(main.lines.values()), main.provisions)
    assert after == budget == {"unassigned": Decimal(cast("str", data["reference_budget"]))}
    assert _remaining(main) - before == Decimal(cast("str", data["remaining_increase"]))
    # Their tasks completed: none of their lines carries an earned value. The trace of the risk on
    # these tasks, on which the empty detail rests, is put by the harness (``merge``), not by the
    # production.
    ended = {str(main.nodes[each].lineage_id) for each in main.tasks if each != study}
    assert len(ended) == len(amounts)
    earned, _, by_task = earned_by(main.indicator_lines(), ended, ())
    assert (earned, by_task) == (Decimal(cast("str", data["earned_value"])), {})


@pytest.mark.requirement("WF-RIS-0060-A")
def test_a_line_budgeted_at_100_that_the_risk_brings_to_130_bears_both_and_is_not_issued_from_it(
    example: Callable[[str], Example],
) -> None:
    # « Après la survenance d'un risque qui porte de 100 à 130 le montant réestimé d'une ligne
    # budgétée à 100, la ligne porte un montant budgété de 100 et un montant réestimé de 130 ; elle
    # n'est pas désignée comme issue de ce risque. » The merge writes the line of the main
    # structure and creates none. That its node takes no trace of the risk is held on the base, by
    # ``test_an_occurrence_writes_the_current_figures_alone_and_completes_the_task_it_abandons``
    # (``test_merges_occurrence.py``).
    whole = example("WF-RIS-0060-A#9bb09779ea42")
    data = cast("dict[str, str]", whole["modified"])
    main = _project(whole)
    line = main.line(
        main.task("Réalisation"),
        "Fabrication",
        disbursement=data["budgeted"],
        budgeted=data["budgeted"],
    )
    own = main.copied()
    own.reestimate(own.of(line), unit_disbursement=Decimal(data["own_estimate"]))
    nodes = set(main.nodes)
    found = merge(main, own, uuid4())
    assert [each.held for each in found.written] == [line.node_id]
    assert (line.budgeted_amount, line.reestimated_amount) == (
        Decimal(data["budgeted"]),
        Decimal(data["reestimated"]),
    )
    assert set(main.nodes) == nodes


@pytest.mark.requirement("WF-RIS-0060-A")
def test_a_task_not_started_of_100_the_risk_abandons_is_kept_completed_and_keeps_its_budget(
    example: Callable[[str], Example],
) -> None:
    # « Une tâche non démarrée budgétée à 100 que le risque abandonne est conservée, terminée le
    # jour de la survenance, son reste à engager est nul, et le montant budgété de ses lignes est
    # inchangé. » That its line, which the merge neither designates nor removes, is brought to
    # nought with its budget kept is held on the base, by
    # ``test_an_occurrence_writes_the_current_figures_alone_and_completes_the_task_it_abandons``
    # (``test_merges_occurrence.py``).
    whole = example("WF-RIS-0060-A#700192196e52")
    data = cast("dict[str, str]", whole["abandoned"])
    main = _project(whole)
    own = main.copied()
    task = main.task(data["task"])
    line = main.line(task, "Pose", disbursement=data["budgeted"], budgeted=data["budgeted"])
    others = _remaining(main) - line.reestimated_amount
    found = merge(main, own, uuid4())
    assert (found.written, found.differences) == ([], [])
    held = main.tasks[task]
    assert (held.progress, held.started_on, held.completed_on) == ("completed", DAY, DAY)
    assert _remaining(main) - others == Decimal(data["remaining"])
    assert line.budgeted_amount == Decimal(data["budgeted"])


@pytest.mark.requirement("WF-RIS-0060-A")
def test_the_report_names_the_task_of_100_the_risk_abandons_completed_and_an_earned_value_of_100(
    example: Callable[[str], Example],
) -> None:
    # « Le compte rendu d'une survenance qui abandonne une tâche budgétée à 100 nomme cette tâche
    # comme terminée et annonce une valeur acquise de 100 ; l'abandon à cette étape laisse la
    # révision en cours inchangée. » That the report writes nothing is held on the base, by
    # ``test_the_report_returns_the_counters_read_and_writes_nothing``
    # (``test_risk_occurrence_report.py``).
    whole = example("WF-RIS-0060-A#1640209a578f")
    data = cast("dict[str, str]", whole["abandoned"])
    main = _project(whole)
    own = main.copied()
    task = main.task(data["task"])
    main.line(task, "Pose", disbursement=data["budgeted"], budgeted=data["budgeted"])
    completed = completed_named(merge_found(main, own, uuid4()).plan, None)
    lineage = str(main.nodes[task].lineage_id)
    assert completed == ({"lineage_id": lineage, "label": data["task"], "completed_on": None},)
    completing = {str(each["lineage_id"]) for each in completed}
    added, removed, by_task = earned_by(main.indicator_lines(), completing, ())
    assert (added, removed) == (Decimal(data["earned_value"]), Decimal(0))
    assert by_task == dict.fromkeys(completing, added)
