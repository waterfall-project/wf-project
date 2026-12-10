# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The sheet of a monthly breakdown table, written then read back (US-4270/L1).

``monthly_breakdown_sheet`` alone, without a base: the provenance at the head, the months in
columns, the rows at their level of plan, numbers only, the fixed headers.
"""

from datetime import UTC, datetime
from decimal import Decimal
from io import BytesIO
from typing import TYPE_CHECKING, Any

import pytest
from openpyxl import load_workbook

from waterfall.core.exchanges.interface import (
    BreakdownRow,
    MonthlyBreakdown,
    monthly_breakdown_sheet,
)

if TYPE_CHECKING:
    from openpyxl.worksheet.worksheet import Worksheet

D = Decimal
AT = datetime(2026, 12, 10, 14, 30, tzinfo=UTC)


def breakdown(rows: tuple[BreakdownRow, ...]) -> MonthlyBreakdown:
    """Give a table of two natures over three months, its provenance, in euros."""
    return MonthlyBreakdown(
        sheet="Dépenses",
        provenance=(("Projet", "Poste de commande"), ("Révision", "v1.0")),
        computed_at=AT,
        label_header="Nature / catégorie de coût",
        number_format='#,##0.00 "EUR"',
        months=("2026-11", "2026-12", "2027-01"),
        rows=rows,
        monthly_totals=(("2026-11", D("100.10")), ("2026-12", D("0.00")), ("2027-01", D("5"))),
        total=D("105.10"),
    )


def level_of(sheet: Worksheet, number: int) -> int:
    """Give the level of plan of a row of a sheet (openpyxl does not type its dimensions)."""
    dimension: Any = sheet.row_dimensions[number]
    return int(dimension.outline_level)


ROWS = (
    BreakdownRow("Main-d'œuvre", 0, (("2026-11", D("100.10")),), D("100.10")),
    BreakdownRow("Ingénierie", 1, (("2026-11", D("100.10")),), D("100.10")),
    BreakdownRow("Matériel", 0, (("2026-12", D("0.00")), ("2027-01", D("5"))), D("5.00")),
    BreakdownRow("Câbles", 1, (("2026-12", D("0.00")), ("2027-01", D("5"))), D("5.00")),
)


@pytest.mark.story("US-4270")
def test_the_provenance_heads_the_sheet_and_the_table_follows_with_fixed_headers() -> None:
    sheet = load_workbook(BytesIO(monthly_breakdown_sheet(breakdown(ROWS)))).worksheets[0]
    assert sheet.title == "Dépenses"
    values = list(sheet.iter_rows(values_only=True))
    assert values[0][:2] == ("Projet", "Poste de commande")
    assert values[1][:2] == ("Révision", "v1.0")
    # The date of calculation, an Excel date in universal time, then a blank row.
    assert values[2][:2] == ("Calculé le (UTC)", AT.replace(tzinfo=None))
    assert all(each is None for each in values[3])
    assert values[4] == ("Nature / catégorie de coût", "2026-11", "2026-12", "2027-01", "Total")
    assert values[-1][0] == "Total"


@pytest.mark.story("US-4270")
def test_the_figures_are_numbers_a_month_left_out_is_blank_and_a_zero_given_is_kept() -> None:
    sheet = load_workbook(BytesIO(monthly_breakdown_sheet(breakdown(ROWS)))).worksheets[0]
    values = list(sheet.iter_rows(min_row=6, values_only=True))
    assert values[0] == ("Main-d'œuvre", 100.1, None, None, 100.1)
    assert values[2] == ("Matériel", None, 0, 5, 5)
    assert values[4] == ("Total", 100.1, 0, 5, 105.1)
    figures = [cell for row in values for cell in row[1:] if cell is not None]
    assert all(isinstance(each, int | float) for each in figures)
    assert sheet["B6"].number_format == '#,##0.00 "EUR"'


@pytest.mark.story("US-4270")
def test_the_tree_of_the_rows_is_rendered_by_levels_of_plan_the_summary_above() -> None:
    sheet = load_workbook(BytesIO(monthly_breakdown_sheet(breakdown(ROWS)))).worksheets[0]
    levels = [level_of(sheet, number) for number in range(6, 11)]
    assert levels == [0, 1, 0, 1, 0]
    assert sheet.sheet_properties.outlinePr is not None
    assert sheet.sheet_properties.outlinePr.summaryBelow is False


@pytest.mark.story("US-4270")
def test_a_row_of_a_month_outside_the_table_is_a_fault_of_its_exporter() -> None:
    strayed = (BreakdownRow("Matériel", 0, (("2027-02", D("1")),), D("1")),)
    with pytest.raises(KeyError):
        monthly_breakdown_sheet(breakdown(strayed))
