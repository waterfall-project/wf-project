# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""A node as it is read, whole, made the record a reading returns, private to the module.

What a write gives back is a view (``NodeView``); the API writes it as the records of a reading
that writes nothing are written (US-2220, EP-26, "La lecture d'une structure").
"""

from typing import TYPE_CHECKING

from waterfall.core.planning.views import FacetRecord, TaskRecord

if TYPE_CHECKING:
    from waterfall.core.planning.views import NodeRecord, NodeView


def record_of(view: NodeView) -> NodeRecord:
    """Make a node as it is read, whole, a record: what a write gives back is written alike."""
    task = view.task
    if task is None:
        return FacetRecord(
            view.node_id,
            view.lineage_id,
            view.kind,
            view.parent_id,
            view.position,
            view.row_number,
            view.level,
            view.origin_risk_id,
            view.lock_version,
            view.predecessors,
            view.computed_fields,
            view.editable_fields,
            view.facet,
        )
    return TaskRecord(
        node_id=view.node_id,
        lineage_id=view.lineage_id,
        parent_id=view.parent_id,
        position=view.position,
        row_number=view.row_number,
        level=view.level,
        origin_risk_id=view.origin_risk_id,
        lock_version=view.lock_version,
        predecessors=view.predecessors,
        computed_fields=view.computed_fields,
        editable_fields=view.editable_fields,
        label=task.label,
        description=task.description,
        scheduling_mode=task.scheduling_mode,
        duration_value=task.duration_value,
        duration_unit=task.duration_unit,
        start_date=task.start.day,
        start_hours=task.start.hours,
        finish_date=task.finish.day,
        finish_hours=task.finish.hours,
        progress=task.progress,
        started_on=task.started_on,
        completed_on=task.completed_on,
        finish_overdue=task.finish_overdue,
        awaiting_own_lines=task.awaiting_own_lines,
        is_summary=task.is_summary,
        is_milestone=task.is_milestone,
        calendar_id=task.calendar_id,
        calendar_hours=task.calendar_hours,
        total_float=task.total_float,
        is_critical=task.is_critical,
        link_conflicts=task.link_conflicts,
        tracking=task.tracking,
        order_item_id=task.order_item_id,
        work_package_id=task.work_package_id,
        work_breakdown_label=task.work_breakdown_label,
        external_id=task.external_id,
        amounts=task.amounts,
        physical_progress=task.physical_progress,
    )
