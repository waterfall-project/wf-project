# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The copy of the lines of a revision opened from a marked one, private to the module.

The facet of the lines copies them under the nodes the planning copied (``copy_lines``, the
``copy`` hook of ``LINE_FACET``), by one ``INSERT … SELECT`` joined to the identifiers of the
copies (``copies``): five thousand lines sent one by one were most of the ten seconds of the
opening of a revision (US-2240, #3102). The budgeted amount of each comes from the line of its
lineage in the reference revision, joined in the same statement: the lineages are the planning's,
which its interface gives as subqueries (``node_lineages``, ``main_line_lineages``). A provision
line takes so the provision its risk carried in the reference, which the merge that marked the
reference gave the line there (``merged``; #4274).
"""

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Integer, Uuid, func, insert, literal, null, select

from waterfall.core.estimate.keeping import keep_rates
from waterfall.core.estimate.remaining.reviewing import was_reviewed
from waterfall.core.estimate.tables import EstimateLine
from waterfall.core.planning.interface import main_line_lineages, node_lineages
from waterfall.core.projects.interface import project_facts
from waterfall.platform.database import Base, UtcDateTime, copied_columns, copies

if TYPE_CHECKING:
    from typing import Any

    from sqlalchemy import ColumnElement, Select

    from waterfall.core.revisions.interface import RevisionCopy

NOUGHT = Decimal("0.00")
# The figures a line copied from a review keeps as its remaining to commit before it (EP-09).
PREVIOUS = ("quantity", "hours", "unit_disbursement", "reestimated_amount")
LINE = Base.metadata.tables[EstimateLine.__tablename__]
# The line of the same lineage in the reference revision, joined beside the line copied.
REFERENCED = LINE.alias("referenced_line")


def _budgeted(
    copy: RevisionCopy, rows: Select[Any]
) -> tuple[Select[Any], ColumnElement[Any] | None]:
    """Join to the lines copied the line of their lineage in the reference; give its budget.

    The budgeted amount of each line copied is that of the line of the same lineage in the main
    structure of the reference revision — its re-estimated one when it has none (``budgeted_of``)
    —, nought without one; none on a project without a reference, whose lines read their
    re-estimated amount (EP-07). Joined in the statement that copies: the lineages and the budgets
    of the lines, read into the process and sent back, cost the opening of the witness, its own
    estimates whole, a twentieth of its time (US-3070/L6).
    """
    reference = project_facts(copy.session, copy.project_id).reference_revision_id
    if reference is None:
        return rows, None
    lineage = node_lineages(copy.project_id, copy.source)
    held = main_line_lineages(copy.project_id, reference)
    joined = (
        rows.join(lineage, lineage.c.node_id == LINE.c.node_id)
        .outerjoin(held, held.c.lineage_id == lineage.c.lineage_id)
        .outerjoin(
            REFERENCED,
            (REFERENCED.c.project_id == copy.project_id) & (REFERENCED.c.node_id == held.c.node_id),
        )
    )
    budget = func.coalesce(
        REFERENCED.c.budgeted_amount,
        REFERENCED.c.reestimated_amount,
        literal(NOUGHT, LINE.c.budgeted_amount.type),
    )
    return joined, budget


def copy_lines(copy: RevisionCopy) -> None:
    """Copy the lines of the nodes copied into the revision opened (WF-DAT-0010).

    Under the nodes the planning copied (``copy.identifiers``), at their first version, with the
    stamp of the opening; the budgeted amount by the lineage in the reference revision; and, from a
    source marked once its project was In progress, its figures and its re-estimated amount as the
    remaining to commit before the review (``previous_*``), none otherwise (EP-09). The copy of a
    structure into another of the same revision (``copy.within_revision``, a differential opened)
    keeps each line as it is: its budgeted amount and its remaining to commit before, not the
    reference's again. The copy that opens a revision keeps the rates its source was priced at
    (``keep_rates``), which the redating of the copy prices the lines at (US-3070/L6).
    """
    session, ids = copy.session, copy.identifiers
    within = copy.within_revision
    if copy.opening:
        keep_rates(copy)
    if not ids:
        return
    # Joined to every identifier copied, the nodes': a line is copied under the copy of its node.
    node = copies(ids, "copied_line")
    at, author = literal(copy.at, UtcDateTime()), literal(copy.author, Uuid())
    replaced: dict[str, ColumnElement[Any]] = {
        "node_id": node.c.copy,
        "lock_version": literal(1, Integer()),
        "created_at": at,
        "created_by": author,
        "updated_at": at,
        "updated_by": author,
    }
    rows = select().select_from(LINE).join(node, node.c.source == LINE.c.node_id)
    if not within:
        rows, budget = _budgeted(copy, rows)
        replaced["budgeted_amount"] = null() if budget is None else budget
        reviewed = was_reviewed(session, copy.project_id, copy.source)
        for figure in PREVIOUS:
            replaced[f"previous_{figure}"] = LINE.c[figure] if reviewed else null()
    names, columns = copied_columns(LINE, replaced)
    session.execute(
        insert(LINE).from_select(
            names, rows.add_columns(*columns).where(LINE.c.project_id == copy.project_id)
        )
    )
