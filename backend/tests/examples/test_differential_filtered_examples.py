# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric example of the estimate of a differential exported filtered (US-4950/L1).

What the filter keeps (``filtering.kept``), from the lines of the base and of the differential as
the workbook writes them, then the workbook written of it (``write_workbook``) and read back
(``read_workbook``), from the fixture ``estimate/differential_filtered.json``. The reading of the
two structures on a database, and the export through the service, are replayed by
``test_estimate_filtered.py``.
"""

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import UUID, uuid4

import pytest

from waterfall.core.estimate.excel.model import (
    Category,
    Estimate,
    Line,
    Nature,
    Role,
    Scope,
    Tab,
    Task,
)
from waterfall.core.estimate.excel.reader import read_workbook
from waterfall.core.estimate.excel.writer import NO_LOT, write_workbook
from waterfall.core.estimate.filtering import kept

if TYPE_CHECKING:
    from collections.abc import Callable

    from waterfall.core.estimate.filtering import Borne

Example = dict[str, object]
KEY = "WF-INTF-0110-A#bd469ac28825"
ROLE = "TECH"


def _line(lineage: UUID, label: str, hours: str) -> Line:
    """Give a line of labour of one unit, as the workbook writes it."""
    return Line(str(lineage), ROLE, None, label, Decimal(1), hours=Decimal(hours))


def _estimate(tasks: list[Task], scope: Scope) -> Estimate:
    """Give the estimate of the tasks kept, outside any lot, under its scope."""
    return Estimate(
        company="Exemple Industrie",
        client="Client Exemple",
        project="Contrôle d’accès",
        revision="En cours",
        structure=scope.differential,
        reference_year=2026,
        currency="EUR",
        exported_at=datetime(2026, 12, 19, 9, 0, tzinfo=UTC),
        natures=(Nature("Main-d’œuvre", "labour"),),
        categories=(Category("I810", "Main-d’œuvre", "Main-d’œuvre", Decimal(80)),),
        roles=(Role(ROLE, "Technicien", "Atelier", "I810"),),
        subprojects=(),
        lots=(),
        outside_lot=Tab("", NO_LOT, NO_LOT, tuple(tasks)),
        scope=scope,
    )


# The workbook is read in the process of the test (``read_here``): the reading apart of US-5100
# speaks to its process through a pair of sockets, which this directory closes.
@pytest.mark.usefixtures("read_here")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_a_differential_exported_filtered_presents_the_line_added_and_the_line_carried_to_130(
    example: Callable[[str], Example],
) -> None:
    # « Le devis d'un différentiel qui ajoute une ligne sous une tâche existante, porte de 100 à 130
    # heures une ligne existante et retire une tâche, exporté filtré, ne présente que la ligne
    # ajoutée et la ligne modifiée, celle-ci avec 130 heures, sous leurs tâches ; il ne présente ni
    # la tâche retirée ni aucune ligne inchangée, et sa présentation nomme le différentiel. »
    data = example(KEY)
    base = cast("dict[str, list[dict[str, str]]]", data["base"])
    added = cast("dict[str, str]", data["added"])
    modified = cast("dict[str, str]", data["modified"])
    labels = cast("list[str]", base["tasks"])
    tasks = {label: uuid4() for label in labels}
    lineages = {each["label"]: uuid4() for each in base["lines"]}
    lineages[added["label"]] = uuid4()
    held: dict[UUID, Borne] = {
        lineages[each["label"]]: (
            tasks[each["task"]],
            _line(lineages[each["label"]], each["label"], each["hours"]),
        )
        for each in base["lines"]
    }
    # The differential: the task removed and its line gone, a line added, a line carried to 130.
    own = {key: borne for key, borne in held.items() if borne[0] != tasks[str(data["removed"])]}
    own[lineages[modified["label"]]] = (
        own[lineages[modified["label"]]][0],
        _line(lineages[modified["label"]], modified["label"], modified["hours"]),
    )
    own[lineages[added["label"]]] = (
        tasks[added["task"]],
        _line(lineages[added["label"]], added["label"], added["hours"]),
    )
    parents = {tasks[label]: None for label in labels if label != data["removed"]}
    # Neither remaining task is added nor modified by the planning: none is designated of itself.
    # The reading of the two structures, the count of the tasks removed and the amount come from the
    # service (``estimate_of``): they are replayed on a database by ``test_estimate_filtered.py``
    # (``test_the_estimate_of_a_differential_exported_filtered_carries_what_it_adds_and_modifies``,
    # one task and one line removed, amount 250). Here the rule alone, on the example's figures.
    found = kept(parents, (held, own), designated=())
    assert found.removed_lines == 1
    written = [
        Task(
            str(lineage),
            str(rank),
            label,
            date(2027, 1, 4),
            date(2027, 1, 29),
            "",
            tuple(
                line
                for task, line in own.values()
                if task == lineage and UUID(line.lineage) in found.lines
            ),
        )
        for rank, (label, lineage) in enumerate(tasks.items(), start=1)
        if lineage in found.tasks
    ]
    scope = Scope(str(data["differential"]), 1, found.removed_lines, None)
    read = read_workbook(write_workbook(_estimate(written, scope)))
    presented = [
        (line.label, (line.task or "").split(" ", 1)[1], line.hours) for line in read.lines
    ]
    assert presented == [
        (each["label"], each["task"], Decimal(each["hours"]))
        for each in cast("list[dict[str, str]]", data["presented"])
    ]
    absents = cast("list[str]", data["absent"])
    entries = " ".join(read.tasks)
    assert all(absent not in entries for absent in absents)
    assert all(each.label not in absents for each in read.lines)
    assert read.scope is not None
    assert str(data["differential"]) in read.scope
