# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric examples of the update and the merge of a differential, without a base (US-4730/L3).

What the merge writes of the lines (``lines_merged``, then ``designated``, WF-REV-0050,
WF-RAE-0010) and of the tasks (``carry_columns``, WF-PLA-0170), once the differential is updated
(``found_lines``), from the fixture ``fixtures/revisions/differential_merge.json``; and what the
update of an own estimate keeps (WF-RIS-0070), from ``fixtures/estimate/own_estimate_update.json``.
The structures are in memory (``structures_support``).
"""

from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import uuid4

import pytest
from structures_support import Structure, merge, merge_found, update

from waterfall.core.estimate.interface import remaining_of_lines

if TYPE_CHECKING:
    from collections.abc import Callable

Example = dict[str, object]


@pytest.mark.requirement("WF-REV-0050-A")
def test_a_line_reestimated_to_140_for_a_budget_of_100_not_designated_keeps_both_after_the_merge(
    example: Callable[[str], Example],
) -> None:
    # « Une ligne réestimée à 140 pour un montant budgété de 100, non désignée par le différentiel,
    # porte toujours 100 et 140 après la fusion. » The differential designates another line of the
    # same task, which the merge writes. That it writes nothing of this one is held on the base, by
    # ``test_a_line_the_differential_does_not_designate_keeps_its_budget_and_its_reestimate``
    # (``test_merges_apply.py``).
    data = cast("dict[str, str]", example("WF-REV-0050-A#1779578395bf")["reestimated_line"])
    main = Structure()
    task = main.task("Réalisation")
    line = main.line(task, "Fabrication", disbursement=data["budgeted"], budgeted=data["budgeted"])
    main.reestimate(line, unit_disbursement=Decimal(data["reestimated"]))
    other = main.line(task, "Transport", disbursement="50.00", budgeted="50.00")
    amendment = main.copied()
    amendment.of(other).unit_disbursement = Decimal("70.00")
    found = merge(main, amendment)
    assert [each.held for each in found.written] == [other.node_id]
    assert (line.budgeted_amount, line.reestimated_amount) == (
        Decimal(data["budgeted"]),
        Decimal(data["reestimated"]),
    )


@pytest.mark.requirement("WF-REV-0050-A")
def test_a_line_reestimated_to_140_since_the_differential_keeps_both_once_updated_then_merged(
    example: Callable[[str], Example],
) -> None:
    # « Une ligne réestimée à 140 après la création du différentiel, pour un montant budgété de
    # 100, non désignée, porte toujours 100 et 140. » The differential still holds 100 when the
    # line is re-estimated: merged as it is, it would designate it; the update makes it take the
    # 140, and the merge finds nothing to write. On the base, that the figure re-estimated stays
    # after the update and the merge is held by
    # ``test_the_merge_applies_only_what_the_differential_designates``
    # (``test_merges_reference.py``), and that a merge writes neither the budgeted nor the
    # re-estimated amount of a line not designated by
    # ``test_a_line_the_differential_does_not_designate_keeps_its_budget_and_its_reestimate``
    # (``test_merges_apply.py``).
    data = cast("dict[str, str]", example("WF-REV-0050-A#96932a83414d")["reestimated_line"])
    main = Structure()
    task = main.task("Réalisation")
    line = main.line(task, "Fabrication", disbursement=data["budgeted"], budgeted=data["budgeted"])
    base, amendment = main.copied(), main.copied()
    main.reestimate(line, unit_disbursement=Decimal(data["reestimated"]))
    assert [each.held for each in merge_found(main, amendment).written] == [line.node_id]
    [carried] = update(base, amendment, main)
    assert (carried["change"], carried["fields"]) == ("updated", ["unit_disbursement"])
    found = merge(main, amendment)
    assert (found.written, found.differences) == ([], [])
    assert (line.budgeted_amount, line.reestimated_amount) == (
        Decimal(data["budgeted"]),
        Decimal(data["reestimated"]),
    )


@pytest.mark.requirement("WF-PLA-0170-A")
def test_a_task_attached_to_item_2_that_a_differential_lengthens_keeps_its_attachment(
    example: Callable[[str], Example],
) -> None:
    # « Une tâche rattachée au poste 2 dont un différentiel allonge la durée porte toujours ce
    # rattachement après la fusion. » The differential bears no attachment, which the merge would
    # take off with the duration if it were a column of it. That the base keeps it is held by
    # ``test_a_task_attached_to_an_order_item_keeps_its_attachment_after_the_merge``
    # (``test_merges_apply.py``).
    data = cast("dict[str, str]", example("WF-PLA-0170-A#f074a9bf18fa")["attached_task"])
    item_2 = uuid4()
    main = Structure()
    task = main.task("Réalisation", days=data["days"], order_item=item_2)
    amendment = main.copied()
    [(own, facet)] = amendment.tasks.items()
    assert facet.order_item_id is None
    longer = Decimal(data["days_in_the_differential"])
    amendment.tasks[own] = facet._replace(duration_value=longer)
    merge(main, amendment)
    assert main.tasks[task].duration_value == longer
    assert main.tasks[task].order_item_id == item_2


@pytest.mark.requirement("WF-RAE-0010-A")
def test_an_amendment_from_100_to_150_hours_counts_150_and_a_line_reestimated_keeps_140(
    example: Callable[[str], Example],
) -> None:
    # « Après un avenant qui porte de 100 à 150 heures une ligne non réestimée d'une tâche non
    # démarrée, le reste à engager compte 150 heures ; une ligne réestimée à 140 avant l'avenant
    # garde 140. » The amendment brings both lines to 150 hours.
    data = cast("Example", example("WF-RAE-0010-A#ad832f038c00")["amended_hours"])
    before, amended = cast("str", data["before"]), Decimal(cast("str", data["amended"]))
    main = Structure()
    task = main.task("Réalisation")
    lines = [main.line(task, label, hours=before) for label in ("Soudure", "Câblage")]
    main.reestimate(lines[1], hours=Decimal(cast("str", data["reestimated"])))
    amendment = main.copied()
    for each in lines:
        amendment.reestimate(amendment.of(each), hours=amended)
    merge(main, amendment)
    remaining = remaining_of_lines(main.indicator_tasks(), main.indicator_lines())
    for each, name in zip(
        lines, ("remaining_not_reestimated", "remaining_reestimated"), strict=True
    ):
        expected = cast("dict[str, str]", data[name])
        assert each.hours == Decimal(expected["hours"]), name
        assert remaining.by_line[each.node_id] == Decimal(expected["amount"]), name


@pytest.mark.requirement("WF-RIS-0070-A")
def test_a_line_the_own_estimate_brings_to_130_hours_and_the_project_to_110_keeps_130_and_is_named(
    example: Callable[[str], Example],
) -> None:
    # « Une ligne que le devis propre porte à 130 heures et que le projet a réestimée à 110 garde
    # 130 après la mise à jour, et le compte rendu la nomme. »
    data = example("WF-RIS-0070-A#812c8f07b789")
    base_hours, own_hours, main_hours = (
        cast("str", data[name]) for name in ("base_hours", "own_hours", "main_hours")
    )
    main = Structure()
    line = main.line(main.task("Étude"), cast("str", data["line"]), hours=base_hours)
    base, own = main.copied(), main.copied()
    own.reestimate(own.of(line), hours=Decimal(own_hours))
    main.reestimate(line, hours=Decimal(main_hours))
    [kept] = update(base, own, main)
    assert own.of(line).hours == Decimal(own_hours)
    values = cast("dict[str, dict[str, dict[str, str]]]", kept["values"])
    assert {
        "change": kept["change"],
        "label": kept["label"],
        "fields": kept["fields"],
        **{side: held["estimate_line"]["hours"] for side, held in values.items()},
    } == data["kept"]
