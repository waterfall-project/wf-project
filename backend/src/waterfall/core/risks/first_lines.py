# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The cost line a risk is declared with, private to the module (US-4990/L1).

``RiskWrite.first_line`` is the first line added to the own estimate of the risk, written in the
operation of its declaration so that its severity and its provision are recorded with it
(WF-RIS-0010, WF-RIS-0080). It designates a task of the main structure by its node; the line is
written under the task of the own estimate of the same lineage (WF-DAT-0030), by the interface of
the estimate, as a line created in a grid is: the same rules, the same refusals, each given under
``/first_line/…`` — the facet under ``/first_line/estimate_line/…``, the task under
``/first_line/task_node_id``. The task is the one named, else the one that bears the provision. The
severity and the provision follow from the write of the own estimate (``follow_own_estimate``).
"""

from typing import TYPE_CHECKING

from waterfall.core.estimate.interface import create_declared_line
from waterfall.core.planning.interface import task_of, task_of_lineage
from waterfall.platform.errors import (
    VALIDATION_FAILED,
    FieldError,
    UnprocessableError,
)

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.planning.interface import Place, TaskNamed, Writer
    from waterfall.core.risks.views import FirstLine

UNKNOWN_TASK = "UNKNOWN_TASK"
FIRST_LINE = "/first_line"
LINE_TASK = f"{FIRST_LINE}/task_node_id"
# The pointers a line created in a grid refuses by, and where they point in the declaration.
_FACET, _BEARER = "/estimate_line", "/parent_id"


def line_task(
    session: Session,
    place: Place,
    first_line: FirstLine | None,
    faults: list[FieldError],
) -> TaskNamed | None:
    """Judge the task a first line designates in the main structure; none if it designates none.

    A node that is no task of the structure is a fault of ``/first_line/task_node_id``.
    """
    if first_line is None or first_line.task_node_id is None:
        return None
    task = task_of(session, place.project_id, place.structure_id, first_line.task_node_id)
    if task is None:
        faults.append(FieldError(LINE_TASK, UNKNOWN_TASK))
    return task


def _pointed(fault: FieldError) -> FieldError:
    """Give a refusal of the creation of a line as the declaration points at its field."""
    pointer = fault.pointer
    if pointer == _BEARER:
        pointer = LINE_TASK
    elif pointer.startswith(_FACET):
        pointer = f"{FIRST_LINE}{pointer}"
    return FieldError(pointer, fault.code, fault.params)


def write_first_line(
    session: Session,
    place: Place,
    first_line: FirstLine,
    bearer: TaskNamed,
    writer: Writer,
) -> UUID:
    """Write the first line of a risk under its task in the own estimate ``place`` names; give it.

    ``bearer`` the task of the main structure that bears it, found in the own estimate by its
    lineage. Refused as the creation of a line in a grid is (422), the fields pointed under
    ``/first_line``: nothing is written then, the transaction of the declaration being undone.
    """
    task = task_of_lineage(session, place.project_id, place.structure_id, bearer.lineage_id)
    if task is None:
        fault = FieldError(LINE_TASK, UNKNOWN_TASK)
        raise UnprocessableError(VALIDATION_FAILED, fields=(fault,))
    try:
        return create_declared_line(session, place, task.node_id, first_line.estimate_line, writer)
    except UnprocessableError as refused:
        if not refused.fields:
            raise
        fields = tuple(_pointed(each) for each in refused.fields)
        raise type(refused)(refused.code, refused.params, fields) from None
