# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The writes of the facet of a line, private to the module (EP-07, US-1490).

Each runs in the frame the planning opens around a write of the tree — the revision judged, the
entry of the history open, the structure locked and read (``create_line_node``, ``write_facet``) —
and writes the facet with its amounts, computed in its transaction (EP-07, "Le calcul des
montants"): the line judged (``entries``), the hours of its task judged when its role is given
(``TASK_WITHOUT_WORKING_HOURS``), its rate found (``HOURLY_RATE_MISSING``), then priced on the
dates of its task (``costing``). The planning prices again, once it has redated the structure, the
lines of the tasks it moved and of the task the line is written under (``reprice``).

The budgeted amount of a line created is nought on a project that has a reference revision — a new
line has no lineage in it — and null otherwise, read as the re-estimated one (WF-DEV-0020).

What an import sends of a line comes as ``HoursJudged``: the hours of the tasks were judged on the
structure the whole import leaves (``importing``), which writes its lines in one write of the tree;
judged again line by line, against a structure half written, a role given before another could be
refused that the end accepts (US-1550).
"""

from contextlib import nullcontext
from dataclasses import dataclass
from typing import TYPE_CHECKING

from sqlalchemy import Numeric, SmallInteger, Uuid, column, inspect, select, update, values
from sqlalchemy.orm.attributes import flag_modified, set_committed_value

from waterfall.core.cost_settings.interface import categories_of_kind
from waterfall.core.estimate.costing import (
    Basis,
    Figures,
    Priced,
    basis_of,
    calendar_hours,
    judge_working_hours,
    priced,
    product_of,
    rates_of,
    refuse_missing_rate,
)
from waterfall.core.estimate.entries import (
    CREATED_LINE,
    PROVISION,
    AmountOverflowError,
    Draft,
    LineEntry,
    judged_line,
    overflowing,
    refuse_year,
)
from waterfall.core.estimate.pricing import CENT
from waterfall.core.estimate.provisioning import ProvisionEntry, create_provision
from waterfall.core.estimate.recalling import recalled, remembers
from waterfall.core.estimate.tables import AMOUNT_PRECISION, AMOUNT_SCALE, EstimateLine
from waterfall.core.resource_settings.interface import role_calendars, role_categories
from waterfall.platform.database import among
from waterfall.platform.errors import VALIDATION_FAILED, FieldError

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence
    from decimal import Decimal
    from uuid import UUID

    from sqlalchemy.orm import Session

    from waterfall.core.planning.interface import BearingTask, FacetCreation, FacetWrite

NOUGHT = CENT * 0
# Where a load of lines keeps the facets it read ahead, in the memory of its reads (``recalling``).
_AHEAD = "estimate.lines_ahead"
# The type of an amount written by set, that of the columns of the amounts of a line.
AMOUNT = Numeric(AMOUNT_PRECISION, AMOUNT_SCALE)
# The lines written by a statement, four parameters each: far under the 65 535 parameters a
# statement of PostgreSQL takes, and a handful of statements for the thousands of lines of a copy.
PRICED_BATCH = 2_000


@dataclass(frozen=True, slots=True)
class HoursJudged:
    """What an import sends of a line, the hours of its task judged already (US-1550)."""

    entry: LineEntry


def _sent(entry: object) -> tuple[LineEntry, bool]:
    """Give the entry of a line, and whether the hours of its task are judged already."""
    judged = isinstance(entry, HoursJudged)
    sent = entry.entry if isinstance(entry, HoursJudged) else entry
    if not isinstance(sent, LineEntry):
        msg = "a line is written from what the API or an import read of its facet"
        raise TypeError(msg)
    return sent, judged


@dataclass(frozen=True, slots=True)
class Judging:
    """How the hours of the task of a line are judged.

    ``role_changes`` is true at the creation of a line given a role, and when a modification gives
    another role than the line had; ``earlier`` is the role the rows of a paste accepted before
    leave the lines of the task.
    """

    role_changes: bool
    earlier: Mapping[UUID, UUID | None] | None = None


def _priced_draft(
    session: Session,
    held: tuple[UUID, BearingTask, UUID | None],
    draft: Draft,
    basis: Basis,
    judging: Judging,
) -> Priced:
    """Judge the hours of the task of a line whose role changes, find its rate, price it.

    ``held`` is the project, the task that bears the line, and the line, none at its creation;
    ``judging`` says whether the role changes and what the paste has left the other lines.
    """
    project_id, bearer, _ = held
    week = None
    rate = None
    if draft.role is not None:
        if judging.role_changes:
            # The roles of the other lines of the task are read as the database holds them: under a
            # load of lines, what it changed or created and did not flush yet goes out first, lest
            # the hours be judged on roles the load has replaced (#4403); with no line pending, the
            # load keeps its single flush.
            if remembers(session) and any(
                isinstance(each, EstimateLine) for each in (*session.new, *session.dirty)
            ):
                session.flush()
            judge_working_hours(session, held, draft.role.resource_role_id, judging.earlier)
        calendar_id, category_id = draft.role.calendar_id, draft.cost_category_id
        week = recalled(
            session, ("calendar", calendar_id), lambda: calendar_hours(session, [calendar_id])
        )[calendar_id]
        rate = recalled(
            session,
            ("rate", basis, category_id),
            lambda: rates_of(session, project_id, basis, [category_id]),
        ).get(category_id)
        if rate is None:
            raise refuse_missing_rate((draft.cost_category_id, draft.category.label), basis)
    figures = Figures(
        draft.quantity,
        draft.hours,
        draft.unit_disbursement,
        draft.cost_category_id,
        None if draft.role is None else draft.role.calendar_id,
    )
    product = product_of(figures, rate)
    if product is None:
        raise refuse_missing_rate((draft.cost_category_id, draft.category.label), basis)
    amounts = priced(product, bearer, basis, week)
    if overflowing(amounts.base, amounts.reestimated):
        pointer = f"{CREATED_LINE if held[2] is None else ''}/quantity"
        raise AmountOverflowError(
            VALIDATION_FAILED, fields=(FieldError(pointer, VALIDATION_FAILED),)
        )
    refuse_year(amounts.consumption_year, project_id, bearer)
    return amounts


def judged_amounts(
    session: Session, held: tuple[UUID, BearingTask, UUID | None], draft: Draft
) -> None:
    """Refuse, as the write of the line would, a draft it cannot price (#3095, #3827).

    ``held`` is the project, the task that bears the line, and the line, none at its creation. The
    analysis of an import calls it: priced on the task as it stands, a line whose product or whose
    reestimated amount overflows is rejected at the report (``VALIDATION_FAILED`` on ``/quantity``,
    whichever amount overflows: it is the pointer of the entry, not of the amount), and so is a
    labour line whose category has no rate (``HOURLY_RATE_MISSING``), instead of failing the
    application, which refuses both.

    The task is read as the import holds it, not as the other lines of the same file will leave it:
    the reestimated amount of the analysis may differ from that of the application. A line may
    then still fail the application, never be rejected wrongly.
    """
    project_id, bearer, _ = held
    basis = recalled(
        session,
        ("basis", project_id, bearer.revision_id),
        lambda: basis_of(session, project_id, bearer.revision_id),
    )
    _priced_draft(session, held, draft, basis, Judging(role_changes=False))


def judged_priced(
    session: Session,
    held: tuple[UUID, BearingTask],
    entry: LineEntry,
    current: EstimateLine | None,
    earlier: Mapping[UUID, UUID | None] | None = None,
) -> Priced | None:
    """Judge what is sent of a line, created or changed, as far as its price; nothing is written.

    What ``create_line`` and ``change_line`` refuse before they write: the entry (``entries``), the
    hours of the task when the role is new, the rate of the category; a provision line, whose label
    alone is written, is not priced, and gives no amounts. A paste judges its cells so, at its
    preview and again at its confirmation, and reads in the amounts whether a line re-estimated
    keeps a remaining (US-4010). ``earlier`` is the role the lines of the task that the cells before
    it were accepted with leave them: the hours of the task are judged on them.
    """
    project_id, bearer = held
    draft = judged_line(session, held, entry, current)
    if draft.provision:
        return None
    basis = basis_of(session, project_id, bearer.revision_id)
    line = None if current is None else current.node_id
    new_role = current is None or draft.resource_role_id != current.resource_role_id
    return _priced_draft(
        session,
        (project_id, bearer, line),
        draft,
        basis,
        Judging(role_changes=new_role, earlier=earlier),
    )


def create_line(creation: FacetCreation) -> None:
    """Write the facet of a line created under its task, priced (``createNode``); or refuse.

    The provision line a risk asks for is written as the risks ask (``provisioning``, EP-08).
    """
    if isinstance(creation.entry, ProvisionEntry):
        create_provision(creation, creation.entry)
        return
    session, project_id = creation.session, creation.project_id
    entry, judged = _sent(creation.entry)
    draft = judged_line(session, (project_id, creation.bearer), entry, None)
    revision_id = creation.revision_id
    basis = recalled(
        session,
        ("basis", project_id, revision_id),
        lambda: basis_of(session, project_id, revision_id),
    )
    amounts = _priced_draft(
        session,
        (project_id, creation.bearer, None),
        draft,
        basis,
        Judging(role_changes=not judged),
    )
    act = creation.act
    session.add(
        EstimateLine(
            project_id=project_id,
            node_id=creation.node_id,
            revision_id=creation.revision_id,
            kind="estimate_line",
            label=draft.label,
            cost_category_id=draft.cost_category_id,
            resource_role_id=draft.resource_role_id,
            quantity=draft.quantity,
            hours=draft.hours,
            unit_disbursement=draft.unit_disbursement,
            payment_delay_days=draft.payment_delay_days,
            subproject_id=draft.subproject_id,
            base_amount=amounts.base,
            budgeted_amount=NOUGHT if basis.has_reference else None,
            reestimated_amount=amounts.reestimated,
            consumption_year=amounts.consumption_year,
            lock_version=1,
            created_at=act.at,
            created_by=act.author,
            updated_at=act.at,
            updated_by=act.author,
        )
    )
    # A load of lines does not flush each one: the next statement that needs it, or the end of the
    # load, does (``recalling``); what it saves is the reads, which are remembered.
    if not remembers(session):
        session.flush()


def _ahead(session: Session, project_id: UUID) -> dict[UUID, EstimateLine]:
    """Give the facets a load of lines read ahead in a project, not yet given."""
    none: dict[UUID, EstimateLine] = {}
    return recalled(session, (_AHEAD, project_id), lambda: none)


def read_ahead(session: Session, project_id: UUID, node_ids: Collection[UUID]) -> None:
    """Read at once, for a load of lines, the facets of the lines it may change (``read_line``).

    By a statement for them all, as they are in the transaction, rather than one by line: the
    witness changes some fifteen thousand lines in place. Each is given once, then read afresh.
    """
    ahead = _ahead(session, project_id)
    if not node_ids:
        return
    ahead.update(
        (line.node_id, line)
        for line in session.scalars(
            select(EstimateLine)
            .where(EstimateLine.project_id == project_id, among(EstimateLine.node_id, node_ids))
            .execution_options(populate_existing=True)
        )
    )


def read_line(session: Session, project_id: UUID, node_id: UUID) -> EstimateLine:
    """Read the facet of a line under the lock its structure holds, as it is now.

    Under a load of lines, the facet its load read ahead, the first time (``read_ahead``). A line
    the load changed already and has not flushed is flushed first: read afresh, it would otherwise
    lose that change, its counter with it (#4403).
    """
    if remembers(session):
        line = _ahead(session, project_id).pop(node_id, None)
        if line is not None:
            return line
        held = session.identity_map.get(session.identity_key(EstimateLine, (project_id, node_id)))
        if held is not None and inspect(held).modified:
            session.flush()
    return session.scalars(
        select(EstimateLine)
        .where(EstimateLine.project_id == project_id, EstimateLine.node_id == node_id)
        .execution_options(populate_existing=True)
    ).one()


def change_line(write: FacetWrite, sent: LineEntry | HoursJudged) -> None:
    """Write what is sent of the facet of a line, priced again (``updateEstimateLine``); or refuse.

    The budgeted amount is left as it is (WF-DEV-0020); the hours of the task are judged only when
    the role changes, and not for an import, which judged them (``HoursJudged``).
    """
    session = write.session
    # Under a load of lines the changes are not flushed one by one, nor the reads that precede each
    # of them, which would: the lines of a load are written together, by set, when it ends or when
    # a statement that needs them comes (as ``create_line`` does).
    with session.no_autoflush if remembers(session) else nullcontext():
        _change_line(write, sent)
    if not remembers(session):
        session.flush()


def _change_line(write: FacetWrite, sent: LineEntry | HoursJudged) -> None:
    session, project_id = write.session, write.project_id
    entry, judged = _sent(sent)
    line = read_line(session, project_id, write.node_id)
    draft = judged_line(session, (project_id, write.bearer), entry, line)
    revision_id = write.revision_id
    basis = recalled(
        session,
        ("basis", project_id, revision_id),
        lambda: basis_of(session, project_id, revision_id),
    )
    # A provision line keeps the amounts its risk wrote, never projected (WF-RIS-0010; #4378).
    amounts = (
        Priced(line.base_amount, line.reestimated_amount, line.consumption_year)
        if draft.provision
        else _priced_draft(
            session,
            (project_id, write.bearer, write.node_id),
            draft,
            basis,
            Judging(role_changes=not judged and draft.resource_role_id != line.resource_role_id),
        )
    )
    line.label = draft.label
    line.cost_category_id = draft.cost_category_id
    line.resource_role_id = draft.resource_role_id
    line.quantity = draft.quantity
    line.hours = draft.hours
    line.unit_disbursement = draft.unit_disbursement
    line.payment_delay_days = draft.payment_delay_days
    line.subproject_id = draft.subproject_id
    line.base_amount = amounts.base
    line.reestimated_amount = amounts.reestimated
    line.consumption_year = amounts.consumption_year
    line.lock_version += 1
    line.updated_at, line.updated_by = write.act.at, write.act.author
    if remembers(session):
        _written_whole(line)


# The columns a change of a line writes (``change_line``).
_CHANGED = (
    "label",
    "cost_category_id",
    "resource_role_id",
    "quantity",
    "hours",
    "unit_disbursement",
    "payment_delay_days",
    "subproject_id",
    "base_amount",
    "reestimated_amount",
    "consumption_year",
    "updated_at",
    "updated_by",
)


def _written_whole(line: EstimateLine) -> None:
    """Write every column a change sets, those whose value stays included, at the next flush.

    A flush writes of each row the columns that moved, and gathers into one statement only the
    rows next to each other that moved the same ones: the lines of a load, each moving its own,
    went out in thousands of statements, each a round trip. All the same, they go out together.
    """
    for name in _CHANGED:
        flag_modified(line, name)


def reprice(
    session: Session, project_id: UUID, lines: Mapping[UUID, BearingTask]
) -> frozenset[UUID]:
    """Price again the lines named on the dates of their tasks; give those whose amounts moved.

    The labour lines first take the category of their role, as it is now. A rate gone since — the
    reference never takes one away — leaves the base amount as it was, from which the shares are
    cut (EP-07, "Le calcul des montants"). A provision line is never
    projected (WF-RIS-0010): it keeps its amount, the severity weighted by the probability that
    its risk sets, and only its year of consumption follows the dates of its task, also when a
    revision is opened a year later (#3995). The amounts are computed here, line by line, and those
    that moved written by set (``_write_priced``): a revision opened a year later moves most of
    its lines (#3535). A line the dates of its task carry outside 2000-2100 refuses the whole
    repricing, nothing written (``ConsumptionYearError``, US-4050).
    """
    if not lines:
        return frozenset()
    rows = list(
        session.scalars(
            select(EstimateLine)
            .where(EstimateLine.project_id == project_id, EstimateLine.node_id.in_(list(lines)))
            .execution_options(populate_existing=True)
        )
    )
    if not rows:
        return frozenset()
    basis = basis_of(session, project_id, next(iter(lines.values())).revision_id)
    roles = {row.resource_role_id for row in rows if row.resource_role_id is not None}
    calendars = role_calendars(session, roles)
    weeks = calendar_hours(session, calendars.values())
    # The category of a labour line is its role's: a role given another category carries its lines
    # to it, priced below at the rate of the new one (WF-REF-0090, #4788).
    categories = role_categories(session, roles)
    for row in rows:
        if row.resource_role_id is not None:
            row.cost_category_id = categories.get(row.resource_role_id, row.cost_category_id)
    labour = {row.cost_category_id for row in rows if row.resource_role_id is not None}
    rates = rates_of(session, project_id, basis, labour)
    provisions = categories_of_kind(session, PROVISION)
    moved: list[tuple[EstimateLine, Priced]] = []
    for row in rows:
        if row.cost_category_id in provisions:
            year = priced(row.base_amount, lines[row.node_id], basis, None).consumption_year
            refuse_year(year, project_id, lines[row.node_id])
            if year != row.consumption_year:
                moved.append((row, Priced(row.base_amount, row.reestimated_amount, year)))
            continue
        role = row.resource_role_id
        calendar = None if role is None else calendars.get(role)
        figures = Figures(
            row.quantity, row.hours, row.unit_disbursement, row.cost_category_id, calendar
        )
        product = product_of(figures, rates.get(row.cost_category_id))
        week = None if calendar is None else weeks[calendar]
        amounts = priced(
            row.base_amount if product is None else product, lines[row.node_id], basis, week
        )
        if overflowing(amounts.base, amounts.reestimated):
            raise AmountOverflowError(VALIDATION_FAILED)
        refuse_year(amounts.consumption_year, project_id, lines[row.node_id])
        before = (row.base_amount, row.reestimated_amount, row.consumption_year)
        if before != (amounts.base, amounts.reestimated, amounts.consumption_year):
            moved.append((row, amounts))
    _write_priced(session, project_id, moved)
    session.flush()
    return frozenset(row.node_id for row, _ in moved)


def _write_priced(
    session: Session, project_id: UUID, moved: Sequence[tuple[EstimateLine, Priced]]
) -> None:
    """Write the amounts computed of the lines that moved, by set, and keep them on their rows.

    One ``UPDATE ... FROM (VALUES ...)`` by batch of ``PRICED_BATCH`` lines, instead of one by line
    that a flush of the rows would send. The rows the session holds take the amounts written as
    those of the base (``set_committed_value``): they are not dirty, and are not written again.
    """
    for start in range(0, len(moved), PRICED_BATCH):
        batch = moved[start : start + PRICED_BATCH]
        amounts = values(
            column("node_id", Uuid),
            column("base_amount", AMOUNT),
            column("reestimated_amount", AMOUNT),
            column("consumption_year", SmallInteger),
            name="priced",
        ).data(
            [
                (row.node_id, each.base, each.reestimated, each.consumption_year)
                for row, each in batch
            ]
        )
        session.execute(
            update(EstimateLine)
            .where(
                EstimateLine.project_id == project_id,
                EstimateLine.node_id == amounts.c.node_id,
            )
            .values(
                base_amount=amounts.c.base_amount,
                reestimated_amount=amounts.c.reestimated_amount,
                consumption_year=amounts.c.consumption_year,
            )
            .execution_options(synchronize_session=False)
        )
        for row, each in batch:
            set_committed_value(row, "base_amount", each.base)
            set_committed_value(row, "reestimated_amount", each.reestimated)
            set_committed_value(row, "consumption_year", each.consumption_year)


def write_budgeted(
    session: Session, project_id: UUID, moved: Sequence[tuple[EstimateLine, Decimal]]
) -> None:
    """Write the budgeted amounts of the lines whose amount moves, by set; keep them on their rows.

    As the amounts priced (``_write_priced``): one ``UPDATE ... FROM (VALUES ...)`` by batch, where
    a flush sent one statement by line — the designation of the witness's offer gives some fifteen
    thousand lines their budget. The rows take the amount written as that of the base: not dirty.
    """
    for start in range(0, len(moved), PRICED_BATCH):
        batch = moved[start : start + PRICED_BATCH]
        amounts = values(
            column("node_id", Uuid), column("budgeted_amount", AMOUNT), name="budgeted"
        ).data([(row.node_id, amount) for row, amount in batch])
        session.execute(
            update(EstimateLine)
            .where(
                EstimateLine.project_id == project_id,
                EstimateLine.node_id == amounts.c.node_id,
            )
            .values(budgeted_amount=amounts.c.budgeted_amount)
            .execution_options(synchronize_session=False)
        )
        for row, amount in batch:
            set_committed_value(row, "budgeted_amount", amount)
