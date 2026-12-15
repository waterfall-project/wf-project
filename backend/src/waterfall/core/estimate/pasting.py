# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The cells a paste gives a line, judged by the functions of the entry of a cell (US-1560).

The planning hands the estimate the cells of a row that fall on a line, or on a line to create, in
the order of ``NodeColumn`` — the label, then the category, the role, the quantity, the hours, the
unit disbursement, the subproject and the payment delay — each with the text of the spreadsheet. A
category, a role and a subproject are named by their label, a subproject by its code too, as the
export writes it; a figure is a number of the language the user reads in, and an amount keeps two
decimals; a payment delay is a whole number of days: each is read as the same text typed in the
grid is (``planning.cell_reading``, US-3960).

A block copied from a tab of lines of the export (annex B) is matched by its headers (US-3970):
``export_headers`` says what each fills. « Rôle ou catégorie » is read as the import reads it — the
code between the last parentheses of « label (code) », or the code alone (``Reference.named``) —, a
role or a category as the cell names it, handed under ``ROLE_OR_CATEGORY`` and refused as the role's
column (``UNKNOWN_RESOURCE_ROLE``, as the import); « Désignation » fills the label, and an empty one
leaves the label a creation composes; « Tâche » and « ID ligne » no paste carries, the computed
columns none either.

A computed column — the amounts and the year of consumption — is set aside by the planning before
a cell reaches here, with headers or without (#5755), and would be refused by ``COMPUTED_VALUE``; a
column of the remaining to commit is refused by ``FIELD_NOT_ACCEPTED``; a name that designates no
object, or several, is refused as an object unknown (``UNKNOWN_COST_CATEGORY``,
``UNKNOWN_RESOURCE_ROLE``, ``UNKNOWN_SUBPROJECT``). What is read then goes through the very
judgement of ``updateEstimateLine`` and ``createNode`` (``entries``, ``writing.judged_priced``):
the category of a labour line computed,
the fields a kind does not accept, the category of provision reserved to the risks, the hours of the
task left by the role (``TASK_WITHOUT_WORKING_HOURS``), the rate found (``HOURLY_RATE_MISSING``),
every fault named at once on its column; a provision line takes its label alone, its other cells
refused as ``updateEstimateLine`` refuses them (``COMPUTED_VALUE``, ``FIELD_NOT_ACCEPTED``; #4378).
The write is that of ``updateEstimateLine``, or the creation of ``createNode`` for a line created.
The catalogues are read only for the columns of names the row gives (#5663), and once for the whole
block, the first row that gives one reading them for the rows after it (``CellsPasted.cache``).

In the grid of the remaining to commit (``CellsPasted.grid``, US-4010), the figures of a line are
its re-estimated remaining: a row on a line gives its figures alone, any other cell refused
(``FIELD_NOT_ACCEPTED``), judged as ``setLineRemaining`` judges them and written by its function
(``Reestimated``, ``reviewing.reestimate``); a row that creates a line creates it as above. The
headers of the export « Reste à engager » are known there (``layout.HEADERS``), « Jours restants »
and « Débours restant » read as days and as an amount (``remaining.pasted``).
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any
from uuid import UUID

from waterfall.core.cost_settings.interface import categories_labelled
from waterfall.core.estimate.entries import (
    COMPUTED_VALUE,
    FIELD_NOT_ACCEPTED,
    UNKNOWN_COST_CATEGORY,
    UNKNOWN_RESOURCE_ROLE,
    UNKNOWN_SUBPROJECT,
    LineEntry,
    without_held,
)
from waterfall.core.estimate.excel import reader
from waterfall.core.estimate.excel.model import BASE_AMOUNT, REESTIMATED
from waterfall.core.estimate.excel.writer import LINE_HEADERS
from waterfall.core.estimate.importing import reference_of
from waterfall.core.estimate.remaining.excel import layout
from waterfall.core.estimate.remaining.excel.reader import DAYS_HEADER, DISBURSEMENT_HEADER
from waterfall.core.estimate.remaining.pasted import (
    FIGURES,
    REMAINING_DAYS,
    REMAINING_DISBURSEMENT,
    Reestimated,
    from_export,
)
from waterfall.core.estimate.remaining.reviewing import reestimate
from waterfall.core.estimate.tables import LABEL_LENGTH
from waterfall.core.estimate.writing import change_line, judged_priced, read_line
from waterfall.core.planning.interface import (
    LINE_COMPUTED,
    REMAINING_GRID,
    CellRefusal,
    CellsJudged,
    ExportHeader,
    Unread,
    label_key,
    read_decimal,
    read_integer,
)
from waterfall.core.projects.interface import subprojects_coded, subprojects_labelled
from waterfall.core.resource_settings.interface import roles_labelled
from waterfall.platform.errors import UnprocessableError

if TYPE_CHECKING:
    from collections.abc import Callable

    from sqlalchemy.orm import Session

    from waterfall.core.estimate.importing import Reference
    from waterfall.core.estimate.tables import EstimateLine
    from waterfall.core.planning.interface import CellsPasted, FacetWrite

NUMBER_INVALID = "NUMBER_INVALID"
VALUE_TOO_LONG = "VALUE_TOO_LONG"
# The key what the rows of a block read once is kept under, in the cache of the block.
_READS = "estimate.pasting"
# The name the cells of « Rôle ou catégorie » of the export are handed under: each names a role or
# a category, which the row writes; refused, it is the role's column (US-3970).
ROLE_OR_CATEGORY = "role_or_category"
# The columns a paste fills on a line, in the order of ``NodeColumn``, and the field each writes.
FIELDS = {
    "label": "label",
    "cost_category": "cost_category_id",
    "resource_role": "resource_role_id",
    "quantity": "quantity",
    "hours": "hours",
    "unit_disbursement": "unit_disbursement",
    "subproject": "subproject_id",
    "payment_delay_days": "payment_delay_days",
}
COLUMN_OF = {field: column for column, field in FIELDS.items()}
# What the server computes for a line; the columns after them only the remaining to commit writes.
COMPUTED = LINE_COMPUTED
ORDER = (
    *FIELDS,
    "consumption_year",
    "base_amount",
    "budgeted_amount",
    "reestimated_amount",
    "previous_quantity",
    "previous_hours",
    "previous_unit_disbursement",
    "previous_reestimated_amount",
)
NAMES = {
    "cost_category": UNKNOWN_COST_CATEGORY,
    "resource_role": UNKNOWN_RESOURCE_ROLE,
    "subproject": UNKNOWN_SUBPROJECT,
}


def _category_labels(session: Session, _: UUID) -> list[tuple[str, UUID]]:
    return categories_labelled(session)


def _role_labels(session: Session, _: UUID) -> list[tuple[str, UUID]]:
    return roles_labelled(session)


def _subproject_labels(session: Session, project_id: UUID) -> list[tuple[str, UUID]]:
    return subprojects_labelled(session, project_id)


# How the catalogue of each column of names is read, by label (``label_key``); each reads the name
# of its function when it is called, so that a test spies on the call.
_CATALOGUES: dict[str, Callable[[Session, UUID], list[tuple[str, UUID]]]] = {
    "cost_category": _category_labels,
    "resource_role": _role_labels,
    "subproject": _subproject_labels,
}
# The headers of a tab of lines of the export (``writer.LINE_COLUMNS``) a paste fills, and the
# column each fills (US-3970); the import reads the same (``reader``).
_EXPORT_FILLS = {
    reader.ROLE_OR_CATEGORY_HEADER: ExportHeader("resource_role", cell=ROLE_OR_CATEGORY),
    reader.LABEL_HEADER: ExportHeader("label"),
    reader.QUANTITY_HEADER: ExportHeader("quantity"),
    reader.HOURS_HEADER: ExportHeader("hours"),
    reader.DISBURSEMENT_HEADER: ExportHeader("unit_disbursement"),
    reader.PAYMENT_DELAY_HEADER: ExportHeader("payment_delay_days"),
    reader.SUBPROJECT_HEADER: ExportHeader("subproject"),
}
# « Tâche », which the import places a line under, and « ID ligne », its lineage: no paste carries
# them, the lines going below the active row. « Montant (année de réf.) » is the base amount of the
# grid, « Montant réestimé » its re-estimated amount, both computed (« Montant » and « Montant
# Waterfall » of the exports before US-4660 stay read); the other headers are of computed columns
# the grid has not.
_EXPORT_UNCARRIED = (reader.TASK_HEADER, reader.LINEAGE_HEADER)
_EXPORT_COMPUTED = {
    BASE_AMOUNT: ExportHeader("base_amount", "computed"),
    REESTIMATED: ExportHeader("reestimated_amount", "computed"),
}
# The headers of the files exported before US-4660, which a block copied from one still carries.
_EXPORT_LEGACY = {
    "Montant": ExportHeader("base_amount", "computed"),
    "Montant Waterfall": ExportHeader("reestimated_amount", "computed"),
}


# The headers of a tab of lines of the export « Reste à engager » a paste fills, and the column each
# fills (US-4010): the import reads the same (``remaining.excel.reader``). « Montant budgété »,
# « Réestimé à la revue précédente » and « Reste à engager » are the columns of the grid they stand
# for, computed (« Budget » and « Reste précédent » of the exports before US-4660 stay read).
_REMAINING_FILLS = {
    reader.ROLE_OR_CATEGORY_HEADER: ExportHeader("resource_role", cell=ROLE_OR_CATEGORY),
    reader.LABEL_HEADER: ExportHeader("label"),
    DAYS_HEADER: ExportHeader("hours", cell=REMAINING_DAYS),
    DISBURSEMENT_HEADER: ExportHeader("unit_disbursement", cell=REMAINING_DISBURSEMENT),
    layout.BUDGETED: ExportHeader("budgeted_amount", "computed"),
    layout.PREVIOUS: ExportHeader("previous_reestimated_amount", "computed"),
    "Reste à engager": ExportHeader("reestimated_amount", "computed"),
}
_REMAINING_LEGACY = {
    "Budget": ExportHeader("budgeted_amount", "computed"),
    "Reste précédent": ExportHeader("previous_reestimated_amount", "computed"),
}


def export_headers(grid: str) -> dict[str, ExportHeader]:
    """Give the headers of a tab of lines of the export of a grid, and what each fills.

    The export writes them fixed and in French (WF-INTF-0180, annex B); a block copied from one is
    pasted as it is (US-3970): the columns the import reads fill their column, « Tâche » and « ID
    ligne » are not carried, the others are computed. The grid of the remaining to commit has the
    headers of « Reste à engager » (US-4010), the estimate's those of the export of the estimate;
    both keep the headers of the exports before US-4660 (« Montant », « Budget »…), still pasted.
    """
    if grid == REMAINING_GRID:
        return {
            header: _REMAINING_FILLS.get(header)
            or ExportHeader(None, "not_carried" if header in _EXPORT_UNCARRIED else "computed")
            for header in layout.HEADERS
        } | _REMAINING_LEGACY
    return {
        header: _EXPORT_FILLS.get(header)
        or _EXPORT_COMPUTED.get(header)
        or ExportHeader(None, "not_carried" if header in _EXPORT_UNCARRIED else "computed")
        for header in LINE_HEADERS
    } | _EXPORT_LEGACY


def _roles(pasted: CellsPasted) -> dict[UUID, UUID | None]:
    """Give the role the rows accepted before this one leave their lines, where they send one."""
    return {
        node_id: each.resource_role_id
        for node_id, each in pasted.earlier
        if isinstance(each, LineEntry) and each.given("resource_role_id")
    }


@dataclass(slots=True)
class _BlockReads:
    """What the rows of a block read once for them all, kept in ``CellsPasted.cache`` (#5700).

    ``catalogues`` the categories, roles and subprojects by the key of their label, by the column
    of names that asked for them; ``coded`` the subprojects by the code a cell gives, ``asked`` the
    codes already looked for; ``reference`` the roles and categories by their code, once a cell of
    « Rôle ou catégorie » asked for them.
    """

    catalogues: dict[str, dict[str, list[UUID]]] = field(
        default_factory=dict[str, dict[str, list[UUID]]]
    )
    coded: dict[str, UUID] = field(default_factory=dict[str, UUID])
    asked: set[str] = field(default_factory=set[str])
    reference: Reference | None = None


def _block_reads(cache: dict[str, object]) -> _BlockReads:
    """Give what the rows of the block read before this one, kept under the key of the estimate."""
    held = cache.get(_READS)
    if not isinstance(held, _BlockReads):
        held = _BlockReads()
        cache[_READS] = held
    return held


class _Lookups:
    """The objects the cells of a row name, each catalogue read once, if a cell names one (#5663).

    ``labelled`` the categories, roles and subprojects by the key of their label, for the columns
    of names the row gives; ``coded`` the subprojects by the code a cell gives; ``reference`` the
    roles and categories by their code, for a cell of « Rôle ou catégorie » (``Reference``). Read
    once for the whole block: what a row reads is kept in ``CellsPasted.cache`` (``_BlockReads``),
    which the rows after it find, at the preview and at the confirmation alike.
    """

    def __init__(self, pasted: CellsPasted, current: EstimateLine | None) -> None:
        session, project_id = pasted.session, pasted.project_id
        reads = _block_reads(pasted.cache)
        given = {column for column, _ in pasted.cells}
        self.labelled = {
            column: _catalogue(reads, column, (session, project_id))
            for column in _CATALOGUES
            if column in given
        }
        texts = {text.strip() for column, text in pasted.cells if column == "subproject"}
        self.coded = reads.coded
        if texts - reads.asked:
            self.coded.update(subprojects_coded(session, project_id, texts - reads.asked))
            reads.asked |= texts
        self.reference: Reference | None = None
        if ROLE_OR_CATEGORY in given:
            if reads.reference is None:
                reads.reference = reference_of(session, project_id)
            self.reference = reads.reference
        self.labour = None if current is None else current.resource_role_id is not None


def _catalogue(
    reads: _BlockReads, column: str, held: tuple[Session, UUID]
) -> dict[str, list[UUID]]:
    """Give a catalogue by the key of its labels, read the first time a row of the block asks."""
    if column not in reads.catalogues:
        reads.catalogues[column] = _by_key(_CATALOGUES[column](*held))
    return reads.catalogues[column]


def _by_key(labelled: list[tuple[str, UUID]]) -> dict[str, list[UUID]]:
    """Group the identifiers by the key their label is compared by (``label_key``, US-3960)."""
    named: dict[str, list[UUID]] = {}
    for label, identifier in labelled:
        named.setdefault(label_key(label), []).append(identifier)
    return named


def _figure(column: str, text: str, language: str) -> dict[str, Any] | CellRefusal:
    """Read the cell of a column of a figure as the same text typed in the grid is read."""
    number = (
        read_integer(text)
        if column == "payment_delay_days"
        else read_decimal(text, language, money=column == "unit_disbursement")
    )
    return (
        CellRefusal(column, number.code, number.params)
        if isinstance(number, Unread)
        else {FIELDS[column]: number}
    )


def _role_or_category(text: str, lookups: _Lookups) -> dict[str, Any] | CellRefusal:
    """Read a cell of « Rôle ou catégorie » as the import does: the role or the category it names.

    By the code of « label (code) », or the code alone; a code a role and a category share is read
    by the kind of the line written, and refused for a line created (``Reference.named``).
    """
    role, category = (None, None)
    if lookups.reference is not None:
        role, category = lookups.reference.named(text.strip(), labour=lookups.labour)
    if role is not None:
        return {"resource_role_id": role.resource_role_id}
    if category is not None:
        return {"cost_category_id": category.cost_category_id}
    return CellRefusal("resource_role", UNKNOWN_RESOURCE_ROLE, {})


def _named(column: str, text: str, lookups: _Lookups) -> UUID | None:
    """Give the object a cell of a column of names designates, alone; none otherwise.

    By its label; a subproject by its code too, as the export writes it (US-3970): a text that is
    the label of one and the code of another designates none (``UNKNOWN_SUBPROJECT``).
    """
    named = lookups.labelled[column].get(label_key(text), [])
    coded = lookups.coded.get(text.strip()) if column == "subproject" else None
    if len(named) == 1:
        return named[0] if coded in (None, named[0]) else None
    return coded


def _exported_figure(column: str, text: str, language: str) -> dict[str, Any] | CellRefusal:
    """Read a cell of « Jours restants » or « Débours restant »: days, or an amount (US-4010).

    Read as the same text typed in the column it fills, and refused by that column.
    """
    money = column == REMAINING_DISBURSEMENT
    number = read_decimal(text, language, money=money)
    if isinstance(number, Unread):
        filled = "unit_disbursement" if money else "hours"
        return CellRefusal(filled, number.code, number.params)
    return {column: number}


def _read(column: str, text: str, language: str, lookups: _Lookups) -> dict[str, Any] | CellRefusal:
    """Read the cell of a column into the field it writes, or say why it is refused."""
    if column == ROLE_OR_CATEGORY:
        return _role_or_category(text, lookups)
    if column in (REMAINING_DAYS, REMAINING_DISBURSEMENT):
        return _exported_figure(column, text, language)
    if column not in FIELDS:
        return CellRefusal(column, COMPUTED_VALUE if column in COMPUTED else FIELD_NOT_ACCEPTED, {})
    field = FIELDS[column]
    found: object = None
    code = VALUE_TOO_LONG
    if column == "label":
        found = text if len(text) <= LABEL_LENGTH else None
    elif column in NAMES:
        found = _named(column, text, lookups)
        code = NAMES[column]
    else:
        return _figure(column, text, language)
    if found is None:
        params = {"max_length": LABEL_LENGTH} if column == "label" else {}
        return CellRefusal(column, code, params)
    return {field: found}


def _order(refusal: CellRefusal) -> int:
    """Order the refusals by the column, a whole row first."""
    return -1 if refusal.column is None else ORDER.index(refusal.column)


def _mapped(refused: UnprocessableError, columns: frozenset[str]) -> list[CellRefusal]:
    """Give the refusals of the entry of a cell as those of the cells that hold them.

    A refusal without a field — the hours of the task, the rate — falls on the role, if the row
    gives one, on the category otherwise, and on the row itself if it gives neither. A cell of
    « Rôle ou catégorie » stands for the role's column: the refusal of its role or of its category
    falls on it, when the row gives no category of its own.
    """
    stands = ROLE_OR_CATEGORY in columns and "cost_category" not in columns
    if stands:
        columns |= {"resource_role"}

    def on(pointer: str) -> str | None:
        column = COLUMN_OF.get(pointer.rsplit("/", 1)[-1])
        return "resource_role" if stands and column == "cost_category" else column

    if refused.fields:
        return [CellRefusal(on(each.pointer), each.code, each.params) for each in refused.fields]
    column = next((each for each in ("resource_role", "cost_category") if each in columns), None)
    return [CellRefusal(column, refused.code, refused.params)]


def _same(held: object, value: object) -> bool:
    """Tell a value read of a cell that the line already holds: a text without its outer spaces."""
    if isinstance(held, str) and isinstance(value, str):
        return held.strip() == value.strip()
    return held == value


def _reestimates(pasted: CellsPasted, current: EstimateLine | None) -> bool:
    """Tell a row that re-estimates its line: on a line, in the grid of the remaining to commit."""
    return pasted.grid == REMAINING_GRID and current is not None


def _cells_read(
    pasted: CellsPasted, current: EstimateLine | None
) -> tuple[dict[str, Any], list[CellRefusal]]:
    """Read each cell of a row into the fields it writes; give them, and the cells refused.

    A row that re-estimates its line gives its figures alone (US-4010): a cell of another column is
    refused as ``setLineRemaining`` refuses a field it does not know (``FIELD_NOT_ACCEPTED``), by
    its column, « Rôle ou catégorie » by the role's — unless it says what the line holds, skipped
    then, so that the lines copied from the grid are pasted back as they are. The days and the
    amount of the export are turned into figures (``from_export``).
    """
    lookups = _Lookups(pasted, current)
    reestimates = _reestimates(pasted, current)
    fields: dict[str, Any] = {}
    refusals: list[CellRefusal] = []
    for column, text in pasted.cells:
        read = _read(column, text, pasted.language, lookups)
        if isinstance(read, CellRefusal):
            refusals.append(read)
        elif not reestimates or column in FIGURES:
            fields.update(read)
        elif not all(_same(getattr(current, field), value) for field, value in read.items()):
            named = "resource_role" if column == ROLE_OR_CATEGORY else column
            refusals.append(CellRefusal(named, FIELD_NOT_ACCEPTED, {}))
    refused = {each.column for each in refusals}
    refusals += [
        each for each in from_export(pasted, current, fields) if each.column not in refused
    ]
    return fields, refusals


def judge_line_cell(pasted: CellsPasted) -> CellsJudged:
    """Judge the cells a paste gives a line, or a line to create, every refusal at once (422).

    Read cell by cell, then judged as the entry of a line is, written or created, down to its
    price; nothing is written. The entry judged is what ``write_line_cell`` writes, and what
    ``create_line`` creates the line from. In the grid of the remaining to commit, a line written
    is re-estimated (``Reestimated``), by the figures that change it alone: a row whose figures all
    say what the line holds writes nothing, and gives no entry; one that writes tells whether the
    line keeps a remaining to commit once written (``CellsJudged.keeps_open``), which the planning
    judges the completion of its task on (US-4010). Elsewhere, a provision line leaves aside the
    cells that say what it holds (``without_held``, #5818).
    """
    current = (
        None
        if pasted.node_id is None
        else read_line(pasted.session, pasted.project_id, pasted.node_id)
    )
    fields, refusals = _cells_read(pasted, current)
    if _reestimates(pasted, current):
        fields = {
            field: value
            for field, value in fields.items()
            if not _same(getattr(current, field), value)
        }
        if not fields and not refusals:
            return CellsJudged(())
    elif current is not None:
        changed = without_held(pasted.session, current, fields)
        if not refusals and not changed and fields:
            return CellsJudged(())
        fields = changed
    entry = LineEntry(**fields, sent=frozenset(fields))
    amounts = None
    if fields:
        try:
            held = (pasted.project_id, pasted.bearer)
            amounts = judged_priced(pasted.session, held, entry, current, _roles(pasted))
        except UnprocessableError as refused:
            refused_columns = {each.column for each in refusals}
            refusals += [
                each
                for each in _mapped(refused, frozenset(column for column, _ in pasted.cells))
                if each.column not in refused_columns
            ]
    if refusals:
        return CellsJudged(tuple(sorted(refusals, key=_order)))
    if _reestimates(pasted, current):
        keeps_open = amounts is not None and amounts.reestimated != 0
        return CellsJudged((), Reestimated(entry), keeps_open=keeps_open)
    return CellsJudged((), entry)


def write_line_cell(write: FacetWrite, entry: object) -> None:
    """Write the entry judged on a line, priced again (``updateEstimateLine``).

    A line re-estimated in the grid of the remaining to commit is written by the function of
    ``setLineRemaining``, marked, without a reason (``reestimate``, US-4010).
    """
    if isinstance(entry, Reestimated):
        reestimate(write, entry.figures, None)
        return
    if not isinstance(entry, LineEntry):
        msg = "a line is written from what the judgement of its cells gave"
        raise TypeError(msg)
    change_line(write, entry)
