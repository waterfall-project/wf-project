# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The numeric example of a filtered estimate imported on its differential (US-4730c).

The lines of the file matched with those of the differential (``matched``), each made an entry
(``entry_of``), judged (``drafted``) and accepted (``accepted``), what the file leaves behind
(``left_behind``), then the report (``report_of``) and the writes (``lines_written``), from
``fixtures/estimate/filtered_import.json`` (WF-INTF-0100). The export of the file, its reading and
its application on a database are held by
``test_a_filtered_file_imports_on_its_differential_without_removing_anything``
(``test_estimate_filtered.py``), which also holds that the tasks and the lines absent are unchanged
once the writes are made.
"""

from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, cast
from uuid import UUID, uuid4

import pytest

from waterfall.core.cost_settings.interface import CategoryLabel
from waterfall.core.estimate.applying import lines_written
from waterfall.core.estimate.entries import Named, drafted
from waterfall.core.estimate.excel.reader import ReadLine, WorkbookRead
from waterfall.core.estimate.importing import (
    Aimed,
    Analysis,
    Planned,
    Reference,
    accepted,
    designated_task,
    designations,
    entry_of,
    left_behind,
    matched,
    report_of,
)
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.estimate.writing import HoursJudged
from waterfall.core.planning.interface import Amounts, TaskView, WorkInstant
from waterfall.core.resource_settings.interface import Capacity, RoleView

if TYPE_CHECKING:
    from collections.abc import Callable

Example = dict[str, object]
AT = datetime(2026, 12, 22, 9, tzinfo=UTC)
WEEK = (Decimal(8),) * 5 + (Decimal(0),) * 2
CATEGORY = CategoryLabel(uuid4(), "Main-d'œuvre", "labor", is_active=True, cost_type_is_active=True)


def _role(code: str) -> RoleView:
    return RoleView(
        resource_role_id=uuid4(),
        code=code,
        label="Technicien",
        org_node_id=uuid4(),
        org_node_label="Atelier",
        cost_category_id=CATEGORY.cost_category_id,
        calendar_id=uuid4(),
        calendar_label="Semaine",
        capacity=Capacity(Decimal("151.67"), Decimal(1)),
        is_active=True,
        commands=(),
        created_at=AT,
        created_by=None,
        updated_at=AT,
        updated_by=None,
        lock_version=1,
    )


def _task(label: str) -> TaskView:
    """Give a task of a week, not started, as a reading gives it."""
    return TaskView(
        label=label,
        description=None,
        scheduling_mode="automatic",
        duration_value=Decimal(5),
        duration_unit="d",
        start=WorkInstant(date(2027, 1, 4)),
        finish=WorkInstant(date(2027, 1, 8), Decimal(8)),
        progress="not_started",
        started_on=None,
        completed_on=None,
        finish_overdue=False,
        awaiting_own_lines=False,
        is_summary=False,
        is_milestone=False,
        calendar_id=None,
        calendar_hours=WEEK,
        total_float=None,
        is_critical=False,
        link_conflicts=(),
        tracking=(),
        order_item_id=None,
        work_package_id=None,
        work_breakdown_label=None,
        external_id=None,
        amounts=Amounts(),
        physical_progress=None,
    )


def _differential(data: Example, role: RoleView) -> tuple[Aimed, dict[str, UUID]]:
    """Give the differential as the import reads it, and its tasks by their label."""
    tasks = {label: uuid4() for label in cast("list[str]", data["tasks"])}
    lines: dict[UUID, EstimateLine] = {}
    bearers: dict[UUID, UUID] = {}
    for each in cast("list[dict[str, str]]", data["lines"]):
        line = EstimateLine(
            node_id=uuid4(),
            label=each["label"],
            cost_category_id=role.cost_category_id,
            resource_role_id=role.resource_role_id,
            quantity=Decimal(1),
            hours=Decimal(each["hours"]),
            unit_disbursement=None,
            payment_delay_days=0,
            subproject_id=None,
        )
        lines[uuid4()] = line
        bearers[line.node_id] = tasks[each["task"]]
    held = Aimed(
        uuid4(),
        uuid4(),
        is_main=False,
        tasks={node: _task(label) for label, node in tasks.items()},
        task_lineages={node: uuid4() for node in tasks.values()},
        lines=lines,
        bearers=bearers,
    )
    return held, tasks


def _file(data: Example, held: Aimed) -> WorkbookRead:
    """Give the filtered file as the reader reads it: a line identified bears its lineage."""
    lineages = {line.label: str(lineage) for lineage, line in held.lines.items()}
    lines = tuple(
        ReadLine(
            sheet="Hors lot",
            row=row,
            task=str(each["task"]),
            role_or_category=cast("str", data["role"]),
            label=str(each["label"]),
            quantity=Decimal(1),
            hours=Decimal(str(each["hours"])),
            disbursement=None,
            payment_delay=None,
            subproject=None,
            lineage=lineages[str(each["label"])] if each["identified"] else None,
        )
        for row, each in enumerate(cast("list[dict[str, object]]", data["file"]), start=2)
    )
    return WorkbookRead(lines, (), scope=cast("str", data["scope"]))


@pytest.mark.requirement("WF-INTF-0100-A")
def test_a_filtered_file_updates_the_line_carried_to_150_hours_creates_one_and_leaves_the_rest(
    example: Callable[[str], Example],
) -> None:
    # « Un devis exporté filtré, dont une charge est portée de 130 à 150 heures et auquel une ligne
    # sans identifiant est ajoutée, réimporté sur son différentiel, met à jour la première et crée
    # la seconde ; les tâches et les lignes absentes du fichier sont inchangées. »
    data = example("WF-INTF-0100-A#f5dac2104252")
    role = _role(cast("str", data["role"]))
    reference = Reference({role.code: role}, {}, {}, {role.resource_role_id: role})
    named = Named(role.resource_role_id, role, role.cost_category_id, CATEGORY, None)
    held, tasks = _differential(data, role)
    read = _file(data, held)
    carried = matched(held, read)
    found = Analysis(rejected=carried.rejected)
    for line, current in carried.lines:
        sent = entry_of(line, reference, found.rejected, current)
        assert sent is not None
        task = designated_task(line, held, designations(held, read.tasks))
        assert isinstance(task, UUID)
        assert line.task is not None
        draft = drafted(line.task, sent[0], current, named)
        planned = accepted(held, (line, current), task, sent, draft)
        assert isinstance(planned, Planned)
        found.planned.append(planned)
    found.left, found.removed = left_behind(held, read, carried.taken)

    report = report_of(held, read, found)
    assert (report["filtered"], report["rejected"]) == (True, [])
    assert [[each["change"], each["label"], each["fields"]] for each in report["differences"]] == (
        data["differences"]
    )

    # The writes: the hours of the first line, the second under its task, and nothing else.
    first, second = cast("list[dict[str, str]]", data["file"])
    nodes = {line.label: line.node_id for line in held.lines.values()}
    writes = lines_written(held, found.planned, found.removed)
    assert set(writes.changed) == {nodes[first["label"]]}
    assert found.planned[0].entry.hours == Decimal(first["hours"])
    [(task, created)] = writes.created
    assert task == tasks[second["task"]]
    assert isinstance(created, HoursJudged)
    assert (created.entry.label, created.entry.hours) == (second["label"], Decimal(second["hours"]))
    assert (writes.moved, writes.removed) == ({}, ())

    # The lines absent are left alone because the file is filtered: a whole one would remove them.
    _, removed = left_behind(held, replace(read, scope=None), carried.taken)
    assert removed == [nodes[label] for label in cast("list[str]", data["absent"])]
