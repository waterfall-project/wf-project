# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The lines a paste copies from a grid of the project, judged then written (US-3990/L1).

Rows copied from a grid are pasted whole (WF-IHM-0180; EP-31, decision 8): the planning copies the
tasks the copy names, their subordinates and the links between them, and asks the estimate for the
lines by the hook of its kind (``FacetHooks.duplicate``). Each line copied is created as
``createNode`` creates a line under the task that bears its copy: it keeps what was entered of it —
its label, its role or its category, its quantity, its hours or its unit disbursement, its payment
delay, its subproject —, and nothing of its execution — no remaining re-estimated, no figures of a
reference —; its budgeted amount is that of a line created, nought on a project that has a
reference revision (WF-RAE-0050, WF-DEV-0020; ``create_line``).

It is judged as that creation is (``judged_priced``): a role or a category deactivated since the
copy refuses the line (``INACTIVE_REFERENCE_OBJECT``), and so does a role that would leave its task
without an hour of work, or a category without a rate; the task stays. A refusal falls on the column
of the field it names, a refusal without a field on the role of a labour line, on the category of
another. The lines are judged in the order of the copy, each on the roles the lines accepted before
it under the same task leave (``judge_working_hours``). A provision line of a risk never reaches
here: the planning leaves it out (WF-RIS-0010).

Given the act, the lines are written by the very creation of ``createNode``, their nodes written
already, which judges them again.
"""

from typing import TYPE_CHECKING

from sqlalchemy import select

from waterfall.core.estimate.entries import LineEntry
from waterfall.core.estimate.pasting import COLUMN_OF
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.estimate.writing import create_line, judged_priced
from waterfall.core.planning.interface import CellRefusal, FacetCreation
from waterfall.platform.database import among
from waterfall.platform.errors import UnprocessableError

if TYPE_CHECKING:
    from collections.abc import Mapping
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.planning.interface import BearingTask
    from waterfall.platform.audit import Act


def _entry(line: EstimateLine) -> LineEntry:
    """Give what a creation sends of the copy of a line: what was entered of it.

    A labour line sends its role, its category following from it, and its hours; another line its
    category and its unit disbursement.
    """
    labour = line.resource_role_id is not None
    sent = {"label", "quantity", "payment_delay_days", "subproject_id"}
    if labour:
        sent |= {"resource_role_id"} | ({"hours"} if line.hours is not None else set())
    else:
        sent |= {"cost_category_id"} | (
            {"unit_disbursement"} if line.unit_disbursement is not None else set()
        )
    return LineEntry(
        label=line.label,
        cost_category_id=None if labour else line.cost_category_id,
        quantity=line.quantity,
        resource_role_id=line.resource_role_id,
        hours=line.hours if labour else None,
        unit_disbursement=None if labour else line.unit_disbursement,
        payment_delay_days=line.payment_delay_days,
        subproject_id=line.subproject_id,
        sent=frozenset(sent),
    )


def _refusals(refused: UnprocessableError, entry: LineEntry) -> tuple[CellRefusal, ...]:
    """Give the refusals of the creation of a copy, each on the column of the field it names.

    Without a field — the hours of the task, the rate —, on the role of a labour line, on the
    category of another.
    """
    if refused.fields:
        return tuple(
            CellRefusal(COLUMN_OF.get(each.pointer.rsplit("/", 1)[-1]), each.code, each.params)
            for each in refused.fields
        )
    column = "resource_role" if entry.resource_role_id is not None else "cost_category"
    return (CellRefusal(column, refused.code, refused.params),)


def duplicate_lines(
    session: Session,
    project_id: UUID,
    copies: Mapping[UUID, tuple[UUID, BearingTask]],
    act: Act | None,
) -> dict[UUID, tuple[CellRefusal, ...]]:
    """Judge the copies of lines, or write them given the act (``FacetHooks.duplicate``).

    ``copies`` gives, by line copied, in the order of the copy, the node of its copy and the task
    that will bear it. Each line is judged as the creation of a line under that task, on the roles
    the lines accepted before it under the same task leave; its refusals given by line, none for a
    line accepted. Given the act, each is created so (``create_line``), which refuses what it no
    longer accepts (422).
    """
    rows = {
        line.node_id: line
        for line in session.scalars(
            select(EstimateLine).where(
                EstimateLine.project_id == project_id, among(EstimateLine.node_id, copies)
            )
        )
    }
    judged: dict[UUID, tuple[CellRefusal, ...]] = {}
    earlier: dict[UUID, dict[UUID, UUID | None]] = {}
    for source, (copy, bearer) in copies.items():
        line = rows.get(source)
        if line is None:
            msg = "a line copied bears its facet"
            raise RuntimeError(msg)
        entry = _entry(line)
        if act is not None:
            made = FacetCreation(session, project_id, bearer.revision_id, copy, bearer, entry, act)
            create_line(made)
            judged[source] = ()
            continue
        roles = earlier.setdefault(bearer.task_id, {})
        try:
            judged_priced(session, (project_id, bearer), entry, None, roles)
        except UnprocessableError as refused:
            judged[source] = _refusals(refused, entry)
            continue
        judged[source] = ()
        roles[copy] = line.resource_role_id
    return judged
