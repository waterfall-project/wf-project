# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The sheet of a monthly breakdown table, which every exporter of one fills (US-4270/L1).

The detail of the spending projection and the detail of the workload of a project (WF-IHM-0130),
and that of the aggregated workload of the portfolio (US-4270/L2), are written alike, an Excel
workbook of one sheet that XlsxWriter writes (EP-42, "Modules du noyau et de la plateforme"):

- **the provenance at the head**, the facts the exported image of a chart names — the project, the
  revision and the basis, or the scope —, one per row, a header in column A and its value in B,
  then the date of calculation, an Excel date in universal time;
- **the table**, one column of labels, one per month of the reading, in ascending order without a
  gap, then the total of each row; the rows in the order of the reading, each at the level of plan
  its depth gives — a nature of cost and its categories, a role and its tasks —, the summary above
  its detail; the row of the totals last;
- **numbers only** in the cells of the table, at the number format the exporter names — an amount
  in the currency of the installation, hours —, a month the reading leaves out of a row blank, never
  a zero written in its place, as the screen shows it;
- **headers independent of the language** (WF-INTF-0180): fixed, in French as the formats of
  annex B are, whoever exports.

It is not a format of annex B, and nothing imports it again. The design names
``core/exchanges/interface/workbooks.py`` for it; that file, the bounded opener of a workbook
deposited, holds near the thousand lines a source may have (``make sources``), and the sheet, which
writes and opens nothing, lives beside it.
"""

from dataclasses import dataclass
from io import BytesIO
from typing import TYPE_CHECKING

import xlsxwriter

if TYPE_CHECKING:
    from collections.abc import Sequence
    from datetime import datetime
    from decimal import Decimal

    from xlsxwriter.format import Format
    from xlsxwriter.worksheet import Worksheet

# The fixed headers of the sheet (WF-INTF-0180).
COMPUTED_AT = "Calculé le (UTC)"
TOTAL = "Total"
# The width of the column of the labels, and of a column of figures.
LABEL_WIDTH = 48
FIGURE_WIDTH = 13
DATE_FORMAT = "yyyy-mm-dd hh:mm"


@dataclass(frozen=True, slots=True)
class BreakdownRow:
    """A row of the table: its label, its level of plan, its figures by month and its total.

    ``level`` is 0 for a row of the first level — a nature of cost, a role —, 1 for one under it;
    ``months`` holds the months the reading gives the row, by their name (``2026-11``).
    """

    label: str
    level: int
    months: tuple[tuple[str, Decimal], ...]
    total: Decimal


@dataclass(frozen=True, slots=True)
class MonthlyBreakdown:
    """What a sheet presents: its provenance, the months, the rows and their totals.

    ``provenance`` is the facts at the head, header and value, in order, before the date of
    calculation; ``label_header`` heads the column of the labels; ``number_format`` is the Excel
    format of the figures, which names their unit.
    """

    sheet: str
    provenance: tuple[tuple[str, str], ...]
    computed_at: datetime
    label_header: str
    number_format: str
    months: tuple[str, ...]
    rows: tuple[BreakdownRow, ...]
    monthly_totals: tuple[tuple[str, Decimal], ...]
    total: Decimal


def _write_figures(
    sheet: Worksheet,
    row: int,
    months: Sequence[str],
    figures: tuple[tuple[str, Decimal], ...],
    total: tuple[Decimal, Format],
) -> None:
    """Write the figures of a row under their months, a month without one blank, then the total."""
    column = {month: 1 + index for index, month in enumerate(months)}
    value, figure = total
    for month, amount in figures:
        sheet.write_number(row, column[month], amount, figure)
    sheet.write_number(row, 1 + len(months), value, figure)


def monthly_breakdown_sheet(breakdown: MonthlyBreakdown) -> bytes:
    """Write a monthly breakdown table in a workbook of one sheet; give its bytes.

    A month a row gives that is not one of the months of the table is a fault of the exporter, and
    raises ``KeyError``: the row would not be presented as the screen presents it.
    """
    buffer = BytesIO()
    book = xlsxwriter.Workbook(
        buffer,
        {
            "in_memory": True,
            "strings_to_formulas": False,
            "strings_to_urls": False,
            "strings_to_numbers": False,
            "remove_timezone": True,
        },
    )
    book.set_properties(
        {"title": breakdown.sheet, "author": "Waterfall", "created": breakdown.computed_at}
    )
    bold = book.add_format({"bold": True})
    figure = book.add_format({"num_format": breakdown.number_format})
    total_figure = book.add_format({"num_format": breakdown.number_format, "bold": True})
    stamp = book.add_format({"num_format": DATE_FORMAT, "align": "left"})
    sheet = book.add_worksheet(breakdown.sheet)
    # The summary rows are above their detail: the symbols of the plan stand above, not below.
    sheet.outline_settings(visible=True, symbols_below=False, symbols_right=True, auto_style=False)
    row = 0
    for header, value in breakdown.provenance:
        sheet.write_string(row, 0, header, bold)
        sheet.write_string(row, 1, value)
        row += 1
    sheet.write_string(row, 0, COMPUTED_AT, bold)
    sheet.write_datetime(row, 1, breakdown.computed_at, stamp)
    row += 2
    months = breakdown.months
    sheet.write_string(row, 0, breakdown.label_header, bold)
    for index, month in enumerate(months):
        sheet.write_string(row, 1 + index, month, bold)
    sheet.write_string(row, 1 + len(months), TOTAL, bold)
    sheet.freeze_panes(row + 1, 1)
    for each in breakdown.rows:
        row += 1
        if each.level:
            sheet.set_row(row, None, None, {"level": each.level})
        sheet.write_string(row, 0, each.label, None if each.level else bold)
        _write_figures(sheet, row, months, each.months, (each.total, figure))
    row += 1
    sheet.write_string(row, 0, TOTAL, bold)
    _write_figures(sheet, row, months, breakdown.monthly_totals, (breakdown.total, total_figure))
    sheet.set_column(0, 0, LABEL_WIDTH)
    sheet.set_column(1, 1 + len(months), FIGURE_WIDTH)
    book.close()
    return buffer.getvalue()
