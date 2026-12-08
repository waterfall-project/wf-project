# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The tab « Heures » of the workbook « Devis », and the hours of « Présentation » (US-4020).

The tab by role of annex B, written by ``role_tab`` (the factory that US-4030 takes up for
« Jours »): one row per role of « Paramètres » under its accounting code, a column per lot and for
« Hors lot », the total and the share, a filter that hides what holds no hour. No database: the
workbook is read back with openpyxl, with and without a recalculation.
"""

import re
import zipfile
from dataclasses import replace
from decimal import Decimal
from io import BytesIO
from typing import Any

import pytest
from estimate_workbook_support import (
    cached_summary,
    make_estimate,
    make_line,
    make_task,
    open_workbook,
    workbook_problems,
)
from openpyxl import load_workbook
from xlsxwriter import Workbook

from waterfall.core.estimate.excel.figures import tab_figures
from waterfall.core.estimate.excel.model import Category, Lot, Role, Tab
from waterfall.core.estimate.excel.reader import read_workbook
from waterfall.core.estimate.excel.role_tab import (
    CodeBlock,
    RoleFormats,
    RoleTab,
    criterion,
    write_role_tab,
)
from waterfall.core.estimate.excel.writer import write_workbook
from waterfall.core.estimate.interface import sheet_name

D = Decimal
HEADER = 4
MAX_FORMULA = 8192  # the longest formula Excel opens without repair
RA, ARCH = "Responsable d’affaire A1 (RA-A1)", "Architecte logiciel (ARCH-LOG)"


def _rows(content: bytes) -> list[list[Any]]:
    """Read « Heures » from its header row down, as a viewer that does not recalculate shows it."""
    sheet = load_workbook(BytesIO(content), data_only=True)["Heures"]
    rows = [[cell.value for cell in row] for row in sheet.iter_rows(min_row=HEADER)]
    # The columns after « Part » are the hidden ones, a column of hours per tab.
    shown = rows[0].index("Part") + 1
    return [row[:shown] for row in rows]


@pytest.mark.story("US-4020")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_heures_follows_devis_and_holds_a_row_per_role_under_its_code() -> None:
    content = write_workbook(make_estimate())
    assert open_workbook(content).sheetnames[:3] == ["Présentation", "Devis", "Heures"]
    rows = _rows(content)
    assert rows[0][:2] == ["Code comptable ou rôle", "Libellé"]
    assert [row[0] for row in rows[1:]] == ["I329", ARCH, "I810", RA, "Total"]
    assert rows[1][1] == "Ingénierie logicielle"
    assert [row[2] for row in rows[1:5]] == ["code", "rôle", "code", "rôle"]


@pytest.mark.story("US-4020")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_heures_columns_are_the_lots_and_outside_lot_then_the_total_and_the_share() -> None:
    rows = _rows(write_workbook(make_estimate()))
    assert rows[0][4:] == ["1 Contrôle d’accès", "Hors lot", "Total", "Part"]


@pytest.mark.story("US-4020")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_heures_carries_its_hours_without_a_recalculation() -> None:
    # RA-A1: 5 x 7.4 in the package of the lot, 20 x 7.4 outside; ARCH-LOG: 3 x 7.4 in the lot.
    rows = _rows(write_workbook(make_estimate()))
    by_name = {row[0]: row[4:] for row in rows[1:]}
    assert by_name[RA] == [
        pytest.approx(37),
        pytest.approx(148),
        pytest.approx(185),
        pytest.approx(185 / 207.2),
    ]
    assert by_name[ARCH] == [
        pytest.approx(22.2),
        0,
        pytest.approx(22.2),
        pytest.approx(22.2 / 207.2),
    ]
    assert by_name["I810"] == by_name[RA]
    assert by_name["Total"] == [
        pytest.approx(59.2),
        pytest.approx(148),
        pytest.approx(207.2),
        pytest.approx(1.0),
    ]


@pytest.mark.story("US-4020")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_heures_shows_the_same_total_as_devis_and_presentation() -> None:
    content = write_workbook(make_estimate())
    assert cached_summary(content, "Devis", 10)[8] == pytest.approx(207.2)
    presentation = {row[0]: row[1] for row in _cached_presentation(content)}
    assert presentation["Heures de main-d’œuvre"] == pytest.approx(207.2)
    assert _rows(content)[-1][6] == pytest.approx(207.2)


def _cached_presentation(content: bytes) -> list[tuple[Any, ...]]:
    sheet = load_workbook(BytesIO(content), data_only=True)["Présentation"]
    return list(sheet.iter_rows(values_only=True))


@pytest.mark.story("US-4020")
def test_presentation_gives_the_hours_under_the_breakdown_by_nature_and_no_chart() -> None:
    content = write_workbook(make_estimate())
    labels = [row[0] for row in _cached_presentation(content)]
    assert labels.index("Heures de main-d’œuvre") == labels.index("Total") + 1
    sheet = open_workbook(content)["Présentation"]
    row = labels.index("Heures de main-d’œuvre") + 1
    assert sheet.cell(row, 2).value == "=Devis!I10"
    parts = zipfile.ZipFile(BytesIO(content)).namelist()
    assert not any(name.startswith("xl/charts/") for name in parts)


@pytest.mark.story("US-4020")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_heures_formulas_read_the_tables_and_the_inclus_case_of_devis() -> None:
    sheet = open_workbook(write_workbook(make_estimate()))["Heures"]
    # The first role row is ARCH-LOG; its lot column sums its two tabs, whose hidden columns
    # (after « Part ») read each its table and the case « Inclus » of its row in « Devis ».
    assert sheet["E6"].value == "=SUM(I6:J6)"
    assert sheet["F6"].value == "=SUM(K6:K6)"
    assert sheet["I6"].value == (
        '=IF(Devis!$C$7="Oui",SUMIFS(Lignes_1_1[[Heures totales]],'
        "Lignes_1_1[[Rôle ou catégorie]],$D6),0)"
    )
    assert sheet["J6"].value == (
        '=IF(Devis!$C$8="Oui",SUMIFS(Lignes_1[[Heures totales]],'
        "Lignes_1[[Rôle ou catégorie]],$D6),0)"
    )
    assert str(sheet["K6"].value).startswith('=IF(Devis!$C$9="Oui",SUMIFS(Lignes_hors_lot[[')
    assert sheet["E5"].value == "=SUM(E6:E6)"
    assert sheet["E9"].value == '=SUMIFS(E5:E8,$C$5:$C$8,"rôle")'
    assert sheet["D6"].value == "=" + ARCH


@pytest.mark.story("US-4020")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_heures_follows_the_inclus_case_every_figure_being_a_formula_that_reads_it() -> None:
    sheet = open_workbook(write_workbook(make_estimate()))["Heures"]
    # Every figure of a role, of a code and of the total is a formula: nothing is a constant.
    for row in range(5, 10):
        for column in range(5, 9):
            assert sheet.cell(row, column).data_type == "f"
    assert sheet.column_dimensions["I"].hidden
    assert not sheet.column_dimensions["H"].hidden
    # The hidden column of each tab reads the case « Inclus » of its row of « Devis », one tab
    # after the other: switching a tab to « Non » there takes its hours out of its lot.
    assert [str(sheet.cell(6, column).value).split(",")[0] for column in (9, 10, 11)] == [
        '=IF(Devis!$C$7="Oui"',
        '=IF(Devis!$C$8="Oui"',
        '=IF(Devis!$C$9="Oui"',
    ]


@pytest.mark.story("US-4020")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_roles_and_codes_without_hours_are_hidden_by_a_filter_the_user_lifts() -> None:
    roles = (
        Role("RA-A1", "Responsable d’affaire A1", "Affaires", "I810"),
        Role("ARCH-LOG", "Architecte logiciel", "Ingénierie", "I329"),
        Role("IDLE", "Rôle sans heures", "Ingénierie", "I329"),
        Role("OTHER", "Autre", "Ingénierie", "I555"),
    )
    categories = (
        *make_estimate().categories,
        Category("I555", "Sans heures", "Main-d’œuvre", D(70)),
    )
    content = write_workbook(make_estimate(roles=roles, categories=categories))
    sheet = open_workbook(content)["Heures"]
    names = {str(sheet.cell(row, 1).value): row for row in range(5, sheet.max_row + 1)}
    assert {"Rôle sans heures (IDLE)", "Autre (OTHER)", "I555", "Total"} <= set(names)
    hidden = {name for name, row in names.items() if sheet.row_dimensions[row].hidden}
    assert hidden == {"Rôle sans heures (IDLE)", "Autre (OTHER)", "I555"}
    assert sheet.auto_filter.ref == "A4:H11"
    assert sheet.auto_filter.filterColumn[0].colId == 6
    assert not sheet.row_dimensions[names["Total"]].hidden


@pytest.mark.story("US-4020")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_every_role_of_parameters_has_a_row_even_without_a_line_of_labour() -> None:
    purchase = make_task("3", "Achats", make_line("l-1", category="fo-AINT", disbursement=D(10)))
    outside = Tab("", "Hors lot", "Hors lot", (purchase,))
    content = write_workbook(make_estimate(lots=(), outside_lot=outside))
    rows = _rows(content)
    assert [row[0] for row in rows[1:]] == ["I329", ARCH, "I810", RA, "Total"]
    assert [row[4:] for row in rows[1:]] == [[0, 0, 0]] * 5
    assert workbook_problems(content) == []


@pytest.mark.story("US-4020")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_a_structure_without_a_role_gives_a_heures_tab_with_its_total_only() -> None:
    purchase = make_task("3", "Achats", make_line("l-1", category="fo-AINT", disbursement=D(10)))
    outside = Tab("", "Hors lot", "Hors lot", (purchase,))
    content = write_workbook(make_estimate(roles=(), lots=(), outside_lot=outside))
    rows = _rows(content)
    assert [row[0] for row in rows[1:]] == ["Total"]
    assert workbook_problems(content) == []


@pytest.mark.story("US-4020")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_heures_opens_without_repair_declared_totals_no_circular_formula() -> None:
    assert workbook_problems(write_workbook(make_estimate())) == []


@pytest.mark.story("US-4020")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_heures_uses_only_the_functions_of_the_annex() -> None:
    sheet = open_workbook(write_workbook(make_estimate()))["Heures"]
    used = {
        name
        for row in sheet.iter_rows()
        for cell in row
        if cell.data_type == "f"
        for name in re.findall(r"([A-Z]+)\(", str(cell.value))
    }
    assert used == {"SUM", "SUMIFS", "IF"}


@pytest.mark.story("US-4020")
def test_the_criterion_of_a_role_is_compared_as_typed() -> None:
    assert criterion("Chef de projet (CP)") == "=Chef de projet (CP)"
    assert criterion("Qui? * ~ (X)") == "=Qui~? ~* ~~ (X)"
    assert criterion(">=1 (X)") == "=>=1 (X)"


@pytest.mark.story("US-4020")
def test_a_role_whose_label_holds_wildcards_is_counted_on_its_own_lines() -> None:
    roles = (
        Role("A", "Qui? *", "Service", "I810"),
        Role("B", "Qui? 2", "Service", "I810"),
    )
    tasks = (
        make_task("3", "Gestion", make_line("l-1", role="A", quantity=D(2), hours=D(5))),
        make_task("4", "Suite", make_line("l-2", role="B", quantity=D(1), hours=D(7))),
    )
    outside = Tab("", "Hors lot", "Hors lot", tasks)
    content = write_workbook(make_estimate(roles=roles, lots=(), outside_lot=outside))
    by_name = {row[0]: row[4:] for row in _rows(content)[1:]}
    assert by_name["Qui? * (A)"][:2] == [10, 10]
    assert by_name["Qui? 2 (B)"][:2] == [7, 7]
    sheet = open_workbook(content)["Heures"]
    assert sheet["D6"].value == "=Qui~? ~* (A)"


@pytest.mark.story("US-4020")
def test_a_package_or_a_lot_named_heures_takes_a_number() -> None:
    package = Tab("", "Heures", "Heures", (make_task("1", "Heures"),))
    lot = Tab("2", "Heures", "Heures", (make_task("2", "Heures"),))
    content = write_workbook(
        make_estimate(lots=(Lot("1", "Lot", (package, lot)),), outside_lot=None)
    )
    names = open_workbook(content).sheetnames
    assert names[2] == "Heures"
    assert names[3:5] == ["Heures (2)", "2 Heures"]
    assert sheet_name("Heures", ["Heures"]) == "Heures (2)"


@pytest.mark.story("US-4020")
def test_a_lot_without_a_tab_holds_no_hour_in_heures() -> None:
    content = write_workbook(make_estimate(lots=(Lot("1", "Lot vide", ()),)))
    sheet = open_workbook(content)["Heures"]
    assert sheet["E6"].value == "=0"
    assert workbook_problems(content) == []


@pytest.mark.story("US-4030")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_outside_lot_holds_no_hour_when_the_lines_of_no_lot_have_no_tab() -> None:
    # #5601: a group without a member, « Hors lot » without lines, is written « =0 ».
    content = write_workbook(make_estimate(outside_lot=None))
    sheet = open_workbook(content)["Heures"]
    assert sheet["F6"].value == "=0"
    assert sheet["E6"].value == "=SUM(I6:J6)"
    assert _rows(content)[-1][4:] == [pytest.approx(59.2), 0, pytest.approx(59.2), 1]
    assert workbook_problems(content) == []


@pytest.mark.story("US-4030")
def test_a_code_without_a_role_holds_zero_in_a_tab_by_role() -> None:
    buffer = BytesIO()
    book = Workbook(buffer, {"in_memory": True})
    sheet = book.add_worksheet("Rôles")
    plain = book.add_format()
    fmt = RoleFormats(*([plain] * 11))
    spec = RoleTab(
        "Titre",
        "Note",
        "Code",
        ("Groupe",),
        (range(1),),
        ("Onglet",),
        (CodeBlock("I000", "Sans rôle", ()),),
        lambda _member, criterion: f"LEN({criterion})",
        lambda _member, _entry: 0.0,
    )
    write_role_tab(sheet, spec, fmt)
    book.close()
    assert load_workbook(buffer)["Rôles"]["E5"].value == "=0"


@pytest.mark.story("US-4020")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_the_format_version_stays_one_and_the_import_does_not_read_heures() -> None:
    content = write_workbook(make_estimate())
    presentation = open_workbook(content)["Présentation"]
    assert (presentation["B1"].value, presentation["B2"].value) == ("Devis", 1)
    read = read_workbook(content)
    assert "Heures" not in {line.sheet for line in read.lines}
    assert "Heures" not in read.unread_sheets
    assert read.rejected == ()


@pytest.mark.story("US-4020")
@pytest.mark.requirement("WF-INTF-0110-A")
def test_no_formula_exceeds_the_limit_of_excel_whatever_the_size_of_a_lot() -> None:
    tabs = tuple(
        Tab(
            f"1.{number}",
            f"Poste {number}",
            f"Poste {number}",
            (
                make_task(
                    f"1.{number}", "Gestion", make_line(f"l-{number}", role="RA-A1", hours=D(2))
                ),
            ),
        )
        for number in range(1, 101)
    )
    content = write_workbook(make_estimate(lots=(Lot("1", "Gros lot", tabs),)))
    book = open_workbook(content)
    longest = max(
        len(str(cell.value))
        for sheet in book.worksheets
        for row in sheet.iter_rows()
        for cell in row
        if cell.data_type == "f"
    )
    assert longest < MAX_FORMULA
    sheet = book["Heures"]
    assert sheet["E6"].value == "=SUM(I6:DD6)"
    assert _rows(content)[-1][4] == pytest.approx(200)
    assert workbook_problems(content) == []


@pytest.mark.story("US-4020")
def test_the_hours_of_an_entry_refuse_lines_and_entries_of_different_lengths() -> None:
    line = make_line("l-1", role="RA-A1", hours=D(2))
    figures = tab_figures({}, {}, [("", RA, line)])
    assert figures.hours_of_entry(RA) == 0
    drifted = replace(figures, entries=())
    with pytest.raises(ValueError, match="zip"):
        drifted.hours_of_entry(RA)
