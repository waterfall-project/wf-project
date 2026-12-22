# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The reading of the workbook of an estimate, pure (appendix B; US-1550/L2).

The header first (A1, B1, A2, B2 of the first tab: the format "Devis" and a known version), then
every tab of lines by its headers, whatever their rank: the columns the format does not read, the
empty lines and the line of total of the table are ignored, a number is read in a numeric cell and
a number written as text is rejected (``NUMBER_INVALID``), each line read and each rejection named
by its tab and its Excel row number (WF-INTF-0070, WF-INTF-0080, WF-INTF-0100); « Tâches » gives
the lineage of the task each entry names, and the header alone is read at the opening of an import
(``check_header``, US-1550/L3). Under the header, A3 and B3 say the mention of scope of an estimate
exported filtered, which the opening and the analysis read (``scope_of``, US-4950). The workbook
is opened by the opener of the exchanges, which refuses an archive beyond its bounds before
openpyxl reads it, read-only and by values; only the tabs the format reads are materialised, each
within its bounds of rows and columns (``opened_workbook``, ``bounded_rows``; US-3190). Nothing
here touches a database or a session.
"""

import math
from dataclasses import dataclass
from decimal import Decimal
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from waterfall.core.estimate.excel.scope import SCOPE_LABEL
from waterfall.core.estimate.excel.writer import (
    FIXED_TABS,
    FORMAT_NAME,
    FORMAT_VERSION,
    TASKS,
)
from waterfall.core.exchanges.interface import DAMAGES, opened_workbook
from waterfall.platform.errors import UnprocessableError

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

FILE_FORMAT_UNREADABLE = "FILE_FORMAT_UNREADABLE"
NUMBER_INVALID = "NUMBER_INVALID"

# What the header of the workbook says (appendix B): the name and the version are the writer's
# (US-1550/L1), which exports no constant for the two labels of A1 and A2.
FORMAT_KIND = "estimate"
FORMAT_LABEL = "Format"
VERSION_LABEL = "Version"

# The tabs that are not tabs of lines are the writer's fixed tabs: written for the reading, never
# read as lines. Of them, the reading reads « Tâches » alone, and the header of the first tab.
NOT_LINE_SHEETS = frozenset(FIXED_TABS)
UNREAD_SHEETS = NOT_LINE_SHEETS - {TASKS}
# The rows and the columns of the first tab its header is in: A1, B1, A2, B2, and the mention of
# scope of a filtered export under them, A3 and B3 (US-4950).
HEADER_ROWS = 3
SCOPE_ROW = 2
HEADER_COLUMNS = 2

# The headers of the columns read; the other columns are written for the reader and ignored.
TASK_HEADER = "Tâche"
ROLE_OR_CATEGORY_HEADER = "Rôle ou catégorie"
LABEL_HEADER = "Désignation"
QUANTITY_HEADER = "Quantité"
HOURS_HEADER = "Heures"
DISBURSEMENT_HEADER = "Débours unitaire"
PAYMENT_DELAY_HEADER = "Délai de paiement (j)"
SUBPROJECT_HEADER = "Sous-projet"
LINEAGE_HEADER = "ID ligne"
TOTAL_LABEL = "Total"
# The headers of « Tâches » the reading knows a task by: the entry a line names, and its lineage.
ENTRY_HEADER = "Entrée"
TASK_LINEAGE_HEADER = "ID tâche"

_TEXT_HEADERS = (
    TASK_HEADER,
    ROLE_OR_CATEGORY_HEADER,
    LABEL_HEADER,
    SUBPROJECT_HEADER,
    LINEAGE_HEADER,
)
_NUMBER_HEADERS = (QUANTITY_HEADER, HOURS_HEADER, DISBURSEMENT_HEADER, PAYMENT_DELAY_HEADER)
_ALL_HEADERS = _TEXT_HEADERS + _NUMBER_HEADERS
# The columns a tab of lines cannot lack, in the order of the writer: without them an import would
# create or remove lines, or set amounts, on a column it cannot read (#4421).
_REQUIRED_HEADERS = (
    TASK_HEADER,
    ROLE_OR_CATEGORY_HEADER,
    QUANTITY_HEADER,
    HOURS_HEADER,
    DISBURSEMENT_HEADER,
    LINEAGE_HEADER,
)
_READ_HEADERS = frozenset(_ALL_HEADERS)
# A tab of lines is the one that carries both of these, on whichever row.
_KEY_HEADERS = frozenset({TASK_HEADER, ROLE_OR_CATEGORY_HEADER})


@dataclass(frozen=True, slots=True)
class ReadLine:
    """A line of an estimate as the workbook wrote it, at its tab and its Excel row."""

    sheet: str
    row: int
    task: str | None
    role_or_category: str | None
    label: str | None
    quantity: Decimal | None
    hours: Decimal | None
    disbursement: Decimal | None
    payment_delay: Decimal | None
    subproject: str | None
    lineage: str | None


@dataclass(frozen=True, slots=True)
class Rejection:
    """A cell the reading refuses, at its tab and its Excel row, with its reason and parameters.

    ``lineage`` is the one of the row refused, so that the analysis does not take it for absent.
    """

    sheet: str
    row: int
    code: str
    params: Mapping[str, Any]
    lineage: str | None = None

    def __post_init__(self) -> None:
        """Freeze the parameters: a frozen report must not be changed through them."""
        object.__setattr__(self, "params", MappingProxyType(dict(self.params)))


@dataclass(frozen=True, slots=True)
class WorkbookRead:
    """What a workbook says: the lines read, tab by tab and row by row, and the rejections.

    ``unread_sheets`` names the tabs that are not fixed ones and carry no header read at all;
    ``missing_headers`` gives, by tab with at least one header read, the headers of the columns
    read that the tab lacks, "Tâche" and "Rôle ou catégorie" included (US-3200b); the opening
    refuses the required ones, the rest is the analysis' policy.
    ``tasks`` gives, by the entry « Tâches » lists, the lineage of its task, as the workbook
    writes them (US-1550/L3): the analysis designates the task of a line by it. ``scope`` the
    mention of scope of an estimate exported filtered, as B3 says it (``scope_of``), none for a
    whole one (US-4950).
    """

    lines: tuple[ReadLine, ...]
    rejected: tuple[Rejection, ...]
    unread_sheets: tuple[str, ...] = ()
    missing_headers: Mapping[str, tuple[str, ...]] = MappingProxyType({})
    tasks: Mapping[str, str] = MappingProxyType({})
    scope: str | None = None


def unreadable(
    expected_format: str = FORMAT_KIND,
    expected_version: int = FORMAT_VERSION,
    missing_columns: Sequence[Mapping[str, str]] = (),
) -> UnprocessableError:
    """Build the refusal of a file that is no workbook of the format: the format is the slot's.

    ``missing_columns`` names, when it is not empty, each column read a tab of lines lacks, by its
    ``header`` and its ``sheet`` (``ProblemMissingColumn``; WF-INTF-0070, #4421).
    """
    params: dict[str, Any] = {
        "expected_format": expected_format,
        "expected_version": str(expected_version),
    }
    if missing_columns:
        params["missing_columns"] = [dict(column) for column in missing_columns]
    return UnprocessableError(FILE_FORMAT_UNREADABLE, params)


def refuse_missing_columns(
    missing: Mapping[str, tuple[str, ...]],
    required: Sequence[str],
    expected_format: str,
    expected_version: int,
) -> None:
    """Refuse a workbook one of whose tabs of lines lacks a column the format cannot do without.

    ``missing`` is what the reading found absent, by tab, in the order of the file; the refusal
    names each column of ``required`` a tab lacks, tab by tab, then in the order of ``required``,
    the format's. A header renamed is a column absent. The columns the format reads and can do
    without (the label, the payment delay…) are left to the analysis (WF-INTF-0070, #4421).
    """
    columns = [
        {"header": header, "sheet": sheet}
        for sheet, absent in missing.items()
        for header in required
        if header in absent
    ]
    if columns:
        raise unreadable(expected_format, expected_version, columns)


def text(value: object) -> str | None:
    """Read a cell as text: blank is none, a whole number loses its ``.0``."""
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    stripped = str(value).strip()
    return stripped or None


def is_version(value: object, version: int = FORMAT_VERSION) -> bool:
    """Tell a cell that says the version of the format: a number or its text."""
    if isinstance(value, bool):
        return False
    if isinstance(value, int | float):
        return value == version
    return isinstance(value, str) and value.strip() == str(version)


def cells_of(rows: Sequence[Sequence[object]], rank: int) -> tuple[object, object]:
    """Give the cells A and B of a row, none where the row or the cell is missing."""
    cells = tuple(rows[rank]) if rank < len(rows) else ()
    return (cells[0] if cells else None, cells[1] if len(cells) > 1 else None)


def check_header_rows(
    rows: Sequence[Sequence[object]],
    format_name: str = FORMAT_NAME,
    version: int = FORMAT_VERSION,
    expected_format: str = FORMAT_KIND,
) -> None:
    """Refuse a first tab that does not say the format and a known version in A1, B1, A2, B2.

    The name and the version are the slot's; ``expected_format`` is the kind the refusal names.
    """
    first, second = cells_of(rows, 0), cells_of(rows, 1)
    if (
        text(first[0]) != FORMAT_LABEL
        or text(first[1]) != format_name
        or text(second[0]) != VERSION_LABEL
        or not is_version(second[1], version)
    ):
        raise unreadable(expected_format, version)


def scope_of(rows: Sequence[Sequence[object]]) -> str | None:
    """Read the mention of scope of a filtered estimate: B3 under « Périmètre » in A3 (US-4950).

    None for a whole workbook, which leaves A3 empty; the text of B3, empty if it was erased, for
    a filtered one: it is recognised by A3.
    """
    label, named = cells_of(rows, SCOPE_ROW)
    if text(label) != SCOPE_LABEL:
        return None
    return text(named) or ""


def header_cells(sheet: Any) -> Any:
    """Give the cells of the header of a tab to read, A1 to B3, whatever the width of the tab.

    The rows of a tab the workbook opened gives, which its ``bounded_rows`` reads (US-5100).
    """
    return sheet.iter_rows(max_row=HEADER_ROWS, max_col=HEADER_COLUMNS, values_only=True)


def check_header(
    content: bytes,
    format_name: str = FORMAT_NAME,
    version: int = FORMAT_VERSION,
    expected_format: str = FORMAT_KIND,
) -> None:
    """Refuse a file that is not a workbook saying "Devis" and a known version (US-1550/L3).

    What the opening of an import reads, before any analysis: only the first two rows of the first
    tab, the file opened as ``read_workbook`` opens it. The name, the version and the kind are the
    slot's, as ``check_header_rows`` has them: the remaining to commit reads its header so too.
    """
    try:
        with opened_workbook(content) as opened:
            sheets = opened.worksheets
            rows = opened.bounded_rows(header_cells(sheets[0])) if sheets else None
    except DAMAGES as error:
        raise unreadable(expected_format, version) from error
    if rows is None:
        raise unreadable(expected_format, version)
    check_header_rows(rows, format_name, version, expected_format)


def check_workbook(content: bytes) -> str | None:
    """Refuse a file that is no workbook of an estimate, or whose tab of lines lacks a column.

    What the opening of an import reads before any lock (US-3200): the header, then the headers of
    every tab of lines (``read_workbook``); the refusal names each column missing with its tab.
    Gives the mention of scope of a filtered export, none for a whole one (US-4950).
    """
    check_header(content)
    read = read_workbook(content)
    refuse_missing_columns(read.missing_headers, _REQUIRED_HEADERS, FORMAT_KIND, FORMAT_VERSION)
    return read.scope


def task_entries(rows: Sequence[Sequence[object]]) -> dict[str, str]:
    """Read « Tâches »: the lineage of each entry, below the row of its headers; none without it."""
    entries: dict[str, str] = {}
    columns: tuple[int, int] | None = None
    for row in rows:
        texts = [text(cell) for cell in row]
        if columns is None:
            if ENTRY_HEADER in texts and TASK_LINEAGE_HEADER in texts:
                columns = (texts.index(ENTRY_HEADER), texts.index(TASK_LINEAGE_HEADER))
            continue
        entry, lineage = (texts[rank] if rank < len(texts) else None for rank in columns)
        if entry is not None and lineage is not None:
            entries.setdefault(entry, lineage)
    return entries


def read_number(value: object) -> tuple[Decimal | None, bool]:
    """Read a cell as a decimal; the flag is false for a text, or any value but a number."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None, True
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None, False
    if isinstance(value, float) and not math.isfinite(value):
        return None, False
    return Decimal(repr(value)), True


def header_columns(row: Sequence[object], wanted: Collection[str]) -> dict[str, int]:
    """Give the rank of each column wanted, by its header (the first of two equal headers)."""
    columns: dict[str, int] = {}
    for rank, cell in enumerate(row):
        header = text(cell)
        if header is not None and header in wanted and header not in columns:
            columns[header] = rank
    return columns


def at(row: Sequence[object], columns: Mapping[str, int], header: str) -> object:
    """Give the cell of a row under a header, none where the column or the cell is missing."""
    rank = columns.get(header)
    return row[rank] if rank is not None and rank < len(row) else None


def _is_ignored(texts: Mapping[str, str | None], raws: Mapping[str, object]) -> bool:
    """Tell an empty line, or the line of total of the table (``Total`` and nothing else read)."""
    if any(read_number(raw) != (None, True) for raw in raws.values()):
        return False
    others = [value for header, value in texts.items() if header != TASK_HEADER]
    if any(value is not None for value in others):
        return False
    return texts[TASK_HEADER] in {None, TOTAL_LABEL}


def _read_sheet(
    name: str, rows: Sequence[Sequence[object]]
) -> tuple[list[ReadLine], list[Rejection], dict[str, int] | None]:
    """Read the lines of a tab: none if no row carries the headers of a tab of lines.

    The last item is the columns found: those of the row that carries both keys, else those of
    the first row that carries any header read (no line is read then), none without any.
    """
    lines: list[ReadLine] = []
    rejected: list[Rejection] = []
    columns: dict[str, int] | None = None
    partial: dict[str, int] | None = None
    for number, row in enumerate(rows, start=1):
        if columns is None:
            found = header_columns(row, _READ_HEADERS)
            columns = found if found.keys() >= _KEY_HEADERS else None
            if columns is None and found and partial is None:
                partial = found
            continue
        texts = {header: text(at(row, columns, header)) for header in _TEXT_HEADERS}
        raws = {header: at(row, columns, header) for header in _NUMBER_HEADERS}
        if _is_ignored(texts, raws):
            continue
        numbers = {header: read_number(raw) for header, raw in raws.items()}
        refusals = [
            Rejection(
                name,
                number,
                NUMBER_INVALID,
                {"header": header, "value": str(raws[header])},
                texts[LINEAGE_HEADER],
            )
            for header, (_, valid) in numbers.items()
            if not valid
        ]
        if refusals:
            rejected += refusals
            continue
        lines.append(
            ReadLine(
                sheet=name,
                row=number,
                task=texts[TASK_HEADER],
                role_or_category=texts[ROLE_OR_CATEGORY_HEADER],
                label=texts[LABEL_HEADER],
                quantity=numbers[QUANTITY_HEADER][0],
                hours=numbers[HOURS_HEADER][0],
                disbursement=numbers[DISBURSEMENT_HEADER][0],
                payment_delay=numbers[PAYMENT_DELAY_HEADER][0],
                subproject=texts[SUBPROJECT_HEADER],
                lineage=texts[LINEAGE_HEADER],
            )
        )
    return lines, rejected, columns or partial


def load_sheets(
    content: bytes,
    *,
    unread: Collection[str] = UNREAD_SHEETS,
    expected_format: str = FORMAT_KIND,
    expected_version: int = FORMAT_VERSION,
) -> list[tuple[str, list[tuple[Any, ...]]]]:
    """Open the workbook and read the tabs the format reads, in their order, each within bounds.

    A tab of ``unread`` is not materialised: the first tab, its header rows alone, any other
    left out. Any damage of the file, an archive beyond the bounds of the opener, or a tab read
    beyond its rows or columns is ``FILE_FORMAT_UNREADABLE`` (US-3190). In ``read_only`` mode the
    XML of a tab is parsed while iterating, so both steps are guarded.
    """
    sheets: list[tuple[str, list[tuple[Any, ...]]]] = []
    try:
        with opened_workbook(content) as opened:
            for rank, sheet in enumerate(opened.worksheets):
                if sheet.title not in unread:
                    sheets.append(
                        (sheet.title, opened.bounded_rows(sheet.iter_rows(values_only=True)))
                    )
                elif rank == 0:
                    sheets.append((sheet.title, opened.bounded_rows(header_cells(sheet))))
    except DAMAGES as error:
        raise unreadable(expected_format, expected_version) from error
    return sheets


def read_workbook(content: bytes) -> WorkbookRead:
    """Read the workbook of an estimate: its header, then every tab of lines.

    Raises ``FILE_FORMAT_UNREADABLE`` (``expected_format``, ``expected_version``) for a file that
    is no workbook, whose XML is damaged, beyond the bounds of the opener or with a tab read beyond
    its rows or columns, or whose first tab does not say the format "Devis" and a known version.
    """
    sheets = load_sheets(content)
    if not sheets:
        raise unreadable()
    check_header_rows(sheets[0][1])
    lines: list[ReadLine] = []
    rejected: list[Rejection] = []
    unread: list[str] = []
    missing: dict[str, tuple[str, ...]] = {}
    tasks: dict[str, str] = {}
    for name, rows in sheets:
        if name == TASKS:
            tasks = task_entries(rows)
        if name in NOT_LINE_SHEETS:
            continue
        sheet_lines, sheet_rejected, columns = _read_sheet(name, rows)
        lines += sheet_lines
        rejected += sheet_rejected
        if columns is None:
            unread.append(name)
            continue
        absent = tuple(header for header in _ALL_HEADERS if header not in columns)
        if absent:
            missing[name] = absent
    return WorkbookRead(
        tuple(lines),
        tuple(rejected),
        tuple(unread),
        MappingProxyType(missing),
        MappingProxyType(tasks),
        scope_of(sheets[0][1]),
    )
