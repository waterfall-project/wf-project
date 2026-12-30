# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The copy of the lines of a revision opened from a marked one, private to the module.

The facet of the lines copies them under the nodes the planning copied (``copy_lines``, the
``copy`` hook of ``LINE_FACET``), by one ``INSERT … SELECT`` joined to the identifiers of the
copies (``copies``): five thousand lines sent one by one were most of the ten seconds of the
opening of a revision (US-2240, #3102). The budgeted amount of each comes from the line of its
lineage in the reference revision, joined in the same statement: the lineages are the planning's,
which its interface gives as subqueries (``line_lineages``). A provision
line takes so the provision its risk carried in the reference, which the merge that marked the
reference gave the line there (``merged``; #4274). A copy from a revision of another year of
reference also projects the unit disbursement of the lines but labour and provision, by the
inflation of the project (``_project_disbursements``; US-4060).
"""

from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Integer,
    Numeric,
    Uuid,
    bindparam,
    column,
    func,
    insert,
    literal,
    null,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import ARRAY

from waterfall.core.cost_settings.interface import categories_of_kind
from waterfall.core.estimate.entries import DISBURSEMENT_DIGITS, PROVISION, AmountOverflowError
from waterfall.core.estimate.keeping import keep_rates, projected_rate
from waterfall.core.estimate.remaining.reviewing import was_reviewed
from waterfall.core.estimate.tables import DISBURSEMENT_PRECISION, DISBURSEMENT_SCALE, EstimateLine
from waterfall.core.planning.interface import line_lineages
from waterfall.core.projects.interface import project_facts
from waterfall.core.revisions.interface import reference_year_of
from waterfall.platform.database import Base, UtcDateTime, copied_columns, copies
from waterfall.platform.decimals import exceeds_precision
from waterfall.platform.errors import VALIDATION_FAILED

if TYPE_CHECKING:
    from typing import Any

    from sqlalchemy import ColumnElement, Select
    from sqlalchemy.sql.selectable import TableValuedAlias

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
    lineage = line_lineages(copy.project_id, copy.source, "every")
    held = line_lineages(copy.project_id, reference, "main")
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


def _project_disbursements(copy: RevisionCopy, copied: TableValuedAlias) -> None:
    """Project the unit disbursements of the lines copied from a revision of another year.

    ``copied`` the identifiers of the nodes copied and of their copies (``copies``). Once the lines
    are copied, before the planning prices them again in the revision they enter — the redating of
    the copy at the opening (``redate_copy``), the replay of a recomposition (``compose_end``) —: a
    line priced at its disbursement projected keeps its re-estimated amount, but for the rounding
    to the cent (WF-REV-0060, WF-REV-0080; US-4060). Every line but labour the copy wrote, of each
    structure, the bases and the own estimates included — an own estimate recomposed from a marked
    revision of another year likewise, as its labour lines take the rates of the revision it enters
    —, a provision line left out; projected as a rate kept is (``projected_rate``), by the rate of
    inflation of the project, from the year of the source to that of the revision. At an equal
    year, the disbursement is taken as it is. Each disbursement is projected once, and the lines
    written by one statement joined to the two arrays unnested: they never leave the database
    (#4912).

    A disbursement projected past the digits its column keeps is refused as an amount that crosses
    its column (``AmountOverflowError``, 422 ``VALIDATION_FAILED``), without a field: the opening
    sends none it follows from (#3094); nothing is written.
    """
    session, project_id = copy.session, copy.project_id
    years = (reference_year_of(session, copy.source), reference_year_of(session, copy.target))
    if years[0] == years[1]:
        return
    criteria = (
        EstimateLine.project_id == project_id,
        EstimateLine.node_id.in_(select(copied.c.copy)),
        EstimateLine.resource_role_id.is_(None),
        EstimateLine.cost_category_id.not_in(list(categories_of_kind(session, PROVISION))),
    )
    found = session.scalars(select(EstimateLine.unit_disbursement).where(*criteria).distinct())
    inflation = project_facts(session, project_id).inflation_rate
    moved: dict[Decimal, Decimal] = {}
    for before in found:
        if before is None:
            continue
        after = projected_rate(before, inflation, years)
        if exceeds_precision(after, DISBURSEMENT_DIGITS):
            raise AmountOverflowError(VALIDATION_FAILED)
        if after != before:
            moved[before] = after
    if not moved:
        return
    # Two array parameters, unnested side by side, whatever the number of disbursements: a
    # ``VALUES`` sent two parameters by disbursement, past the 65 535 of PostgreSQL. Not by
    # batches either: the after of one is the before of another, a line projected twice.
    number = Numeric(DISBURSEMENT_PRECISION, DISBURSEMENT_SCALE)
    kept = ARRAY(number)
    before, after = (list(each) for each in zip(*sorted(moved.items()), strict=True))
    projected = (
        func.unnest(bindparam(None, before, type_=kept), bindparam(None, after, type_=kept))
        .table_valued(column("before", number), column("after", number))
        .render_derived(name="projected_disbursement")
    )
    session.execute(
        update(EstimateLine)
        .where(*criteria, EstimateLine.unit_disbursement == projected.c.before)
        .values(unit_disbursement=projected.c.after)
        .execution_options(synchronize_session=False)
    )


def copy_lines(copy: RevisionCopy) -> None:
    """Copy the lines of the nodes copied into the revision opened (WF-DAT-0010).

    Under the nodes the planning copied (``copy.identifiers``), at their first version, with the
    stamp of the opening; the budgeted amount by the lineage in the reference revision; and, from a
    source marked once its project was In progress, its figures and its re-estimated amount as the
    remaining to commit before the review (``previous_*``), none otherwise (EP-09). The copy of a
    structure into another of the same revision (``copy.within_revision``, a differential opened)
    keeps each line as it is: its budgeted amount and its remaining to commit before, not the
    reference's again. The copy that opens a revision keeps the rates its source was priced at
    (``keep_rates``), which the redating of the copy prices the lines at (US-3070/L6). A copy from
    another revision — an opening, a recomposition — projects the unit disbursements of the lines
    it wrote when the year of reference moves (``_project_disbursements``, US-4060).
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
        # Not the source's: the base gives a line that of its node (migration 0081).
        "revision_id": null(),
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
    if not within:
        _project_disbursements(copy, copies(ids, "projected_line"))
