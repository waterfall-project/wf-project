# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The workbook « Reste à engager », written (US-1630/L1).

The pure writer of the workbook of annex B, on a revision in memory: no database, no exchanges. The
workbook is read back with openpyxl and with its own XML, and the checks of ``workbook_problems``
(declared totals, formulas reading their own cell) are run on it. The export that fills the model is
US-1630/L4; the round trip is proved there.
"""

import re
import zipfile
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from io import BytesIO
from typing import TYPE_CHECKING, Any

import pytest
from estimate_workbook_support import workbook_problems
from openpyxl import Workbook, load_workbook

from waterfall.core.estimate.remaining.excel.figures import EMPTY, TOTALS, tab_figures
from waterfall.core.estimate.remaining.excel.layout import TOTALS as LAYOUT_TOTALS
from waterfall.core.estimate.remaining.excel.layout import line_formulas
from waterfall.core.estimate.remaining.excel.layout import tab_names as layout_tab_names
from waterfall.core.estimate.remaining.excel.model import (
    Category,
    Nature,
    RemainingLine,
    RemainingTab,
    RemainingTask,
    RemainingWorkbook,
    Role,
    remaining_days,
)
from waterfall.core.estimate.remaining.excel.reader import read_remaining_workbook
from waterfall.core.estimate.remaining.excel.writer import write_workbook

if TYPE_CHECKING:
    from openpyxl.worksheet.worksheet import Worksheet

    from waterfall.core.estimate.remaining.excel.model import TaskState

D = Decimal
EXPORTED_AT = datetime(2027, 2, 15, 9, 30, tzinfo=UTC)
HEADER_ROW = 15  # the row (from 1) of the header of the table of lines
LITERAL = "=1+1 reste une désignation"
ARCH = "Architecte logiciel (ARCH-LOG)"
PURCHASE = "Appareillage (fo-APPA)"
MAX_FORMULA = 8192  # the longest formula Excel opens without repair


def _labour(lineage: str, role: str, **fields: Any) -> RemainingLine:
    values: dict[str, Any] = {
        "category": None,
        "label": "",
        "budget": D(1000),
        "previous": None,
        "quantity": D(1),
        "hours": D(8),
        "reestimated_amount": D(0),
    }
    return RemainingLine(lineage, role=role, **{**values, **fields})


def _purchase(lineage: str, **fields: Any) -> RemainingLine:
    values: dict[str, Any] = {
        "label": "",
        "budget": D(3672),
        "previous": D(1600),
        "quantity": D(1),
        "hours": D(0),
        "reestimated_amount": D(1200),
    }
    return RemainingLine(lineage, role=None, category="fo-APPA", **{**values, **fields})


def _task(
    number: str, label: str, state: TaskState, *lines: RemainingLine, inflation: str = "1"
) -> Any:
    return RemainingTask(
        lineage=f"t-{number}",
        number=number,
        label=label,
        state=state,
        inflation=D(inflation),
        description=f"Description de {label}",
        lines=lines,
    )


def _book(**changes: Any) -> RemainingWorkbook:
    """Give the revision of the prototype of the specification, as the tests read it."""
    services = RemainingTab(
        "SP-PRE",
        "Prestations",
        D("68567.60"),
        D("21500.00"),
        D(0),
        (
            _task(
                "1.1.2",
                "Développement du logiciel",
                "started",
                _labour("l-1", "ARCH-LOG", quantity=D(3), hours=D(8), previous=D(6000)),
                _labour("l-2", "DEV", quantity=D(1), hours=D(24), label=LITERAL),
            ),
            _task("1.2.2", "Câblage", "not_started", _purchase("l-3"), inflation="1.02"),
        ),
    )
    hardware = RemainingTab(
        "sp-pre",  # the same name as the first, without regard to case
        "Matériel",
        D("7444.00"),
        D("3800.00"),
        D(0),
        (_task("1.2.1", "Approvisionnement", "started", _purchase("l-4", label="Lot 1")),),
    )
    outside = RemainingTab(
        "",
        "",
        D("16724.00"),
        D("4200.00"),
        D("1500.00"),
        (_task("3", "Gestion de projet", "started", _labour("l-5", "RA-A1", quantity=D(12))),),
    )
    values: dict[str, Any] = {
        "company": "Exemple Industrie",
        "client": "Client Exemple",
        "project": "A.ABC.26001 Contrôle d’accès du site de Lyon",
        "revision": "Revue de février (en cours)",
        "structure": "Structure principale",
        "review_date": date(2027, 2, 15),
        "currency": "EUR",
        "exported_at": EXPORTED_AT,
        "hours_per_day": D(8),
        "natures": (
            Nature("Main-d’œuvre", "labour"),
            Nature("Fournitures", "disbursement"),
            Nature("Provisions pour risques", "provision"),
        ),
        "categories": (
            Category("I810", "Gestion d’affaires", "Main-d’œuvre", D(100)),
            Category("I329", "Ingénierie logicielle", "Main-d’œuvre", D(80)),
            Category("fo-APPA", "Appareillage", "Fournitures"),
            Category("PRV", "Provision pour risques", "Provisions pour risques"),
        ),
        "roles": (
            Role("RA-A1", "Responsable d’affaire A1", "Affaires > Activité 1", "I810"),
            Role("ARCH-LOG", "Architecte logiciel", "Ingénierie > Logiciel", "I329"),
            Role("DEV", "Développeur", "Ingénierie > Logiciel", "I329"),
        ),
        "subprojects": (services, hardware),
        "outside": outside,
    }
    values.update(changes)
    return RemainingWorkbook(**values)


def _open(content: bytes) -> Workbook:
    return load_workbook(BytesIO(content))


def _row(sheet: Worksheet, row: int) -> dict[str, Any]:
    """Give a row of a table of lines by header."""
    headers = [cell.value for cell in sheet[HEADER_ROW]]
    values = [cell.value for cell in sheet[row]]
    return {str(header): value for header, value in zip(headers, values, strict=True)}


def _footer(sheet: Worksheet) -> tuple[str, str]:
    """Give the left and the right part of the footer of a tab."""
    footer = sheet.oddFooter
    assert footer is not None
    assert footer.left is not None
    assert footer.right is not None
    return str(footer.left.text), str(footer.right.text)


@pytest.mark.story("US-4660")
@pytest.mark.requirement("WF-INTF-0180-A")
def test_the_lines_tabs_name_two_columns_as_the_grid_does_and_the_summary_is_unchanged(
    content: bytes,
) -> None:
    book = _open(content)
    headers = [cell.value for cell in book["SP-PRE"][HEADER_ROW]]
    assert "Montant budgété" in headers
    assert "Réestimé à la revue précédente" in headers
    assert "Reste à engager" in headers
    assert "Reste précédent" not in headers
    assert "Budget" not in headers
    assert [cell.value for cell in book["Synthèse"][15]][1] == "Budget"


@pytest.fixture(scope="module")
def content() -> bytes:
    return write_workbook(_book())


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_checks_of_the_workbooks_find_no_problem_in_the_workbook(content: bytes) -> None:
    assert workbook_problems(content) == []


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_tabs_are_the_summary_the_subprojects_the_outside_tab_the_tasks_and_the_parameters(
    content: bytes,
) -> None:
    assert _open(content).sheetnames == [
        "Synthèse",
        "Jours",
        "SP-PRE",
        "sp-pre (2)",
        "Hors sous-projet",
        "Tâches",
        "Paramètres",
    ]


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_summary_opens_with_the_format_then_the_facts_the_review_in_b9() -> None:
    sheet = _open(write_workbook(_book()))["Synthèse"]
    assert [sheet[cell].value for cell in ("A1", "B1", "A2", "B2")] == [
        "Format",
        "Reste à engager",
        "Version",
        1,
    ]
    # The facts of annex B, rows 6 to 11; the date of the review in B9, where the import reads it.
    assert [(sheet[f"A{row}"].value, sheet[f"B{row}"].value) for row in range(6, 12)] == [
        ("Entreprise", "Exemple Industrie"),
        ("Client", "Client Exemple"),
        ("Révision", "Revue de février (en cours)"),
        ("Revue du", "2027-02-15"),
        ("Structure", "Structure principale"),
        ("Devise", "EUR"),
    ]
    assert sheet["A4"].value == "A.ABC.26001 Contrôle d’accès du site de Lyon"


@pytest.mark.story("US-4190")
@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_summary_says_the_activity_right_after_the_project_and_the_review_stays_in_b9() -> None:
    # [US-4190] une ligne « Activité » à la synthèse, après le projet ; sans activité, aucune ;
    # la date de la revue reste en B9, où l'import la lit.
    said = _open(write_workbook(_book(activity="NUC Nucléaire")))["Synthèse"]
    bare = _open(write_workbook(_book()))["Synthèse"]
    assert [said["A4"].value, said["A5"].value, said["B5"].value] == [
        bare["A4"].value,
        "Activité",
        "NUC Nucléaire",
    ]
    assert (bare["A5"].value, bare["B5"].value) == (None, None)
    assert (said["A9"].value, said["B9"].value) == ("Revue du", "2027-02-15")
    assert {
        (cell.coordinate, cell.value) for row in said.iter_rows() for cell in row if cell.row != 5
    } == {
        (cell.coordinate, cell.value) for row in bare.iter_rows() for cell in row if cell.row != 5
    }


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_summary_breaks_down_each_subproject_and_the_project_by_formulas(
    content: bytes,
) -> None:
    sheet = _open(content)["Synthèse"]
    headers = [cell.value for cell in sheet[15]]
    assert headers[:7] == [
        "Sous-projet",
        "Budget",
        "Coûts réels",
        "Reste à engager",
        "Projection",
        "Écart au budget",
        "Avancement financier",
    ]
    assert headers[7:] == [
        "Reste — Main-d’œuvre",
        "Reste — Fournitures",
        "Reste — Provisions pour risques",
        "Jours de main-d’œuvre",
    ]
    assert [sheet.cell(16 + i, 1).value for i in range(4)] == [
        "SP-PRE Prestations",
        "sp-pre Matériel",
        "Hors sous-projet",
        "Projet",
    ]
    assert sheet["B16"].value == "='SP-PRE'!$B$4"
    assert sheet["C17"].value == "='sp-pre (2)'!$B$5"
    assert sheet["D18"].value == "='Hors sous-projet'!$B$9"
    assert sheet["J18"].value == "='Hors sous-projet'!$B$7"  # the provisions, from the header
    assert sheet["H16"].value == (
        '=SUMIFS(RAE_SP_PRE[[Reste à engager]],RAE_SP_PRE[[Nature]],"Main-d’œuvre")'
    )
    assert sheet["K16"].value == "=SUM(RAE_SP_PRE[[Jours restants]])"
    assert sheet["B19"].value == "=SUM(B16:B18)"
    assert sheet["G19"].value == '=IF(E19=0,"non calculable",C19/E19)'


@pytest.mark.requirement("WF-INTF-0130-A")
def test_a_tab_opens_with_its_amounts_and_the_indicators_the_table_does_not_hold(
    content: bytes,
) -> None:
    sheet = _open(content)["Hors sous-projet"]
    assert sheet["A1"].value == "Hors sous-projet"
    assert [(sheet[f"A{r}"].value, sheet[f"B{r}"].value) for r in range(4, 8)] == [
        ("Budget du sous-projet", 16724),
        ("Coûts réels imputés", 4200),
        ("Reste à engager du tableau", "=SUBTOTAL(109,RAE_hors_sous_projet[[Reste à engager]])"),
        ("Provisions des risques identifiés", 1500),
    ]
    assert sheet["B9"].value == "=$B$6+$B$7"
    assert sheet["B10"].value == "=$B$5+$B$9"
    assert sheet["B11"].value == "=$B$10-$B$4"
    assert sheet["B12"].value == '=IF($B$10=0,"non calculable",$B$5/$B$10)'
    assert sheet["H14"].value == "Reste au 2027-02-15"


@pytest.mark.requirement("WF-INTF-0130-A")
def test_a_tab_of_lines_lists_the_columns_of_the_annex_in_order(content: bytes) -> None:
    sheet = _open(content)["SP-PRE"]
    assert [cell.value for cell in sheet[HEADER_ROW]] == [
        "Tâche",
        "Description de la tâche",
        "État",
        "Rôle ou catégorie",
        "Désignation",
        "Montant budgété",
        "Réestimé à la revue précédente",
        "Jours restants",
        "Débours restant",
        "Nature",
        "Code comptable",
        "Service",
        "Taux horaire",
        "Main-d’œuvre",
        "Débours",
        "Reste à engager",
        "Type",
        "Coefficient",
        "ID ligne",
    ]


@pytest.mark.requirement("WF-INTF-0130-A")
def test_a_line_of_labour_carries_the_days_left_quantity_times_effort_over_hours_per_day(
    content: bytes,
) -> None:
    sheet = _open(content)["SP-PRE"]
    first, second = _row(sheet, 16), _row(sheet, 17)
    # Three units of eight hours with eight hours a day: three days.
    assert (first["Jours restants"], first["Débours restant"]) == (3, None)
    # One unit of twenty-four hours: three days as well, whatever the quantity.
    assert second["Jours restants"] == 3
    assert (first["Montant budgété"], first["Réestimé à la revue précédente"]) == (1000, 6000)
    assert second["Réestimé à la revue précédente"] is None


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_days_follow_the_hours_per_day_of_the_installation() -> None:
    assert remaining_days(D(3), D(8), D(8)) == D(3)
    assert remaining_days(D(1), D(24), D(8)) == D(3)
    assert remaining_days(D(3), D(8), D("7.5")) == D("3.2")
    sheet = _open(write_workbook(_book(hours_per_day=D("7.5"))))
    assert sheet["Paramètres"]["B2"].value == 7.5
    assert _row(sheet["SP-PRE"], 16)["Jours restants"] == pytest.approx(3.2)


@pytest.mark.requirement("WF-INTF-0130-A")
def test_a_line_of_disbursement_carries_the_amount_reestimated_not_days(content: bytes) -> None:
    row = _row(_open(content)["sp-pre (2)"], 16)
    assert (row["Jours restants"], row["Débours restant"]) == (None, 1200)
    assert row["Rôle ou catégorie"] == PURCHASE
    assert row["Désignation"] == "Lot 1"
    assert (row["Montant budgété"], row["Réestimé à la revue précédente"]) == (3672, 1600)
    assert row["ID ligne"] == "l-4"
    assert _row(_open(content)["SP-PRE"], 16)["Rôle ou catégorie"] == ARCH


@pytest.mark.requirement("WF-INTF-0130-A")
def test_a_text_typed_stays_a_text_never_a_formula(content: bytes) -> None:
    sheet = _open(content)["SP-PRE"]
    cell = sheet.cell(17, 5)
    assert cell.value == LITERAL
    assert cell.data_type == "s"


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_table_has_a_declared_total_row_ten_empty_rows_and_a_hidden_lineage(
    content: bytes,
) -> None:
    sheet = _open(content)["SP-PRE"]
    table = sheet.tables["RAE_SP_PRE"]
    # The header, three lines, ten empty rows, the total row.
    assert table.ref == "A15:S29"
    assert table.totalsRowCount == 1
    declared = {
        column.name: column.totalsRowFunction
        for column in table.tableColumns
        if column.totalsRowFunction
    }
    assert declared["Jours restants"] == "custom"
    assert set(declared) == {
        "Montant budgété",
        "Réestimé à la revue précédente",
        "Jours restants",
        "Débours restant",
        "Main-d’œuvre",
        "Débours",
        "Reste à engager",
    }
    assert sheet.cell(29, 1).value == "Total"
    assert all(_row(sheet, row)["Tâche"] is None for row in range(19, 29))
    # The type, the coefficient and the lineage: columns Q to S, grouped and hidden.
    hidden = sheet.column_dimensions["Q"]
    assert (hidden.min, hidden.max, hidden.hidden) == (17, 19, True)
    assert not sheet.column_dimensions["P"].hidden


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_calculated_columns_are_formulas_that_name_their_table(content: bytes) -> None:
    sheet = _open(content)["SP-PRE"]
    row = _row(sheet, 20)  # the first of the prepared rows
    for header in ("Description de la tâche", "État", "Nature", "Code comptable", "Taux horaire"):
        assert row[header].startswith("=IF(")
    assert "RAE_SP_PRE[[#This Row],[Jours restants]]" in row["Main-d’œuvre"]
    assert "*HeuresParJour*" in row["Main-d’œuvre"]
    assert "RAE_SP_PRE[[#This Row],[Coefficient]]" in row["Main-d’œuvre"]
    assert "RAE_SP_PRE[[#This Row],[Débours restant]]" in row["Débours"]
    assert row["Reste à engager"].endswith("[Main-d’œuvre]]+RAE_SP_PRE[[#This Row],[Débours]])")


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_lists_of_choice_cover_the_tasks_the_roles_and_the_amounts_left(
    content: bytes,
) -> None:
    sheet = _open(content)["SP-PRE"]
    validations = {
        str(item.sqref): (item.type, item.formula1)
        for item in sheet.data_validations.dataValidation
    }
    # Every tab offers every task not completed: the four of the workbook, whichever it bears.
    assert validations["A16:A415"] == ("list", "'Tâches'!$A$5:$A$8")
    assert validations["D16:D415"] == ("list", "'Paramètres'!$A$5:$A$8")
    assert validations["H16:H415"][0] == "decimal"
    assert validations["I16:I415"][0] == "decimal"
    assert _open(content)["sp-pre (2)"].data_validations.dataValidation[0].formula1 == (
        "'Tâches'!$A$5:$A$8"
    )


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_tasks_tab_gives_each_task_once_with_its_lineage_its_state_and_its_inflation(
    content: bytes,
) -> None:
    sheet = _open(content)["Tâches"]
    assert [cell.value for cell in sheet[4]] == [
        "Entrée",
        "ID tâche",
        "État",
        "Coefficient",
        "Description",
    ]
    assert [cell.value for cell in sheet[5]] == [
        "1.1.2 Développement du logiciel",
        "t-1.1.2",
        "démarrée",
        1,
        "Description de Développement du logiciel",
    ]
    # The tasks are those of the workbook, each once, in the order of the plan.
    assert [cell.value for cell in sheet["A"]][4:] == [
        "1.1.2 Développement du logiciel",
        "1.2.1 Approvisionnement",
        "1.2.2 Câblage",
        "3 Gestion de projet",
    ]
    assert [cell.value for cell in sheet[7]][2:4] == ["non démarrée", 1.02]


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_parameters_hold_the_reference_and_the_hours_per_day(content: bytes) -> None:
    sheet = _open(content)["Paramètres"]
    assert (sheet["A2"].value, sheet["B2"].value) == ("Heures par jour", 8)
    assert [cell.value for cell in sheet[4]][:3] == ["Entrée", "Genre", "Code"]
    assert [cell.value for cell in sheet[5]] == [
        "Responsable d’affaire A1 (RA-A1)",
        "Rôle",
        "RA-A1",
        "Responsable d’affaire A1",
        "Affaires > Activité 1",
        "Main-d’œuvre",
        "Main-d’œuvre",
        "I810",
        100,
    ]
    # The provision comes last, outside the list of choice.
    assert sheet["A9"].value == "Provision pour risques (PRV)"


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_tasks_and_the_parameters_are_protected_and_the_others_are_not(
    content: bytes,
) -> None:
    book = _open(content)
    assert {name: book[name].protection.sheet for name in book.sheetnames} == {
        "Synthèse": False,
        "Jours": False,
        "SP-PRE": False,
        "sp-pre (2)": False,
        "Hors sous-projet": False,
        "Tâches": True,
        "Paramètres": True,
    }


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_logo_and_the_footer_are_those_of_the_estimate(content: bytes) -> None:
    archive = zipfile.ZipFile(BytesIO(content))
    assert [name for name in archive.namelist() if name.startswith("xl/media/")] == [
        "xl/media/image1.png"
    ]
    book = _open(content)
    for sheet in book.worksheets:
        left, right = _footer(sheet)
        assert left.startswith("© 2027 Exemple Industrie — Généré par Waterfall le ")
        assert "2027-02-15 09:30" in left
        assert right == "Page &P / &N"
    assert "www.waterfall-project.pro" in str(book["Synthèse"]["A23"].value)


@pytest.mark.requirement("WF-INTF-0130-A")
def test_a_long_company_does_not_break_the_limit_of_the_footer() -> None:
    book = _open(write_workbook(_book(company="Société & " + "Z" * 400)))
    assert len(_footer(book["Synthèse"])[0]) < 255


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_same_revision_gives_the_same_workbook_whoever_exports_it() -> None:
    assert write_workbook(_book()) == write_workbook(_book())


@pytest.mark.requirement("WF-INTF-0130-A")
def test_a_revision_without_a_tab_gives_the_blank_model() -> None:
    blank = _open(write_workbook(_book(subprojects=(), outside=None)))
    assert blank.sheetnames == ["Synthèse", "Jours", "Hors sous-projet", "Tâches", "Paramètres"]
    sheet = blank["Hors sous-projet"]
    assert sheet.tables["RAE_hors_sous_projet"].ref == "A15:S26"
    assert blank["Tâches"]["A5"].value is None


@pytest.mark.requirement("WF-INTF-0130-A")
def test_a_currency_is_the_installations_in_the_amount_format() -> None:
    sheet = _open(write_workbook(_book(currency="USD")))["SP-PRE"]
    assert sheet["B4"].number_format == '#,##0.00 "$"'


@pytest.mark.requirement("WF-INTF-0130-A")
def test_hours_per_day_that_is_not_positive_is_refused() -> None:
    with pytest.raises(ValueError, match="hours per day"):
        write_workbook(_book(hours_per_day=D(0)))


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_service_column_turns_an_empty_text_into_an_empty_text() -> None:
    key = "T[[#This Row],[Rôle ou catégorie]]"
    assert line_formulas("T")["Service"] == (
        f'=IF({key}="","",IFERROR(INDEX(Referentiel[[Service]],'
        f'MATCH({key},Referentiel[[Entrée]],0))&"","?"))'
    )


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_summary_and_the_tabs_of_lines_are_printed_in_landscape(content: bytes) -> None:
    book = _open(content)
    for name in ("Synthèse", "SP-PRE", "sp-pre (2)", "Hors sous-projet"):
        assert book[name].page_setup.orientation == "landscape", name


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_hours_per_day_is_a_defined_name_the_formulas_use(content: bytes) -> None:
    book = _open(content)
    assert book.defined_names["HeuresParJour"].attr_text == "'Paramètres'!$B$2"
    formula = line_formulas("T")["Main-d’œuvre"]
    assert "HeuresParJour" in formula
    assert "$B$2" not in formula
    archive = zipfile.ZipFile(BytesIO(content))
    assert '<definedName name="HeuresParJour">' in archive.read("xl/workbook.xml").decode()


@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_bands_are_merged_across_their_columns(content: bytes) -> None:
    book = _open(content)
    assert {str(r) for r in book["SP-PRE"].merged_cells.ranges} == {"H14:I14"}
    assert {str(r) for r in book["Synthèse"].merged_cells.ranges} == {"H14:K14"}


def _cached(content: bytes, name: str) -> Worksheet:
    """Open a tab as a viewer that does not recalculate shows it: the value each formula caches."""
    return load_workbook(BytesIO(content), data_only=True)[name]


@pytest.mark.story("US-3640")
def test_each_calculated_cell_of_a_line_carries_its_value_without_a_recalculation(
    content: bytes,
) -> None:
    sheet = _cached(content, "SP-PRE")
    labour, second, purchase = (_row(sheet, row) for row in (16, 17, 18))
    assert [labour[header] for header in ("Nature", "Code comptable", "Service", "Type")] == [
        "Main-d’œuvre",
        "I329",
        "Ingénierie > Logiciel",
        "Main-d’œuvre",
    ]
    assert labour["Description de la tâche"] == "Description de Développement du logiciel"
    assert (labour["État"], labour["Taux horaire"], labour["Coefficient"]) == ("démarrée", 80, 1)
    # 3 days of 8 hours at 80, then the same for the second line of the task.
    assert [labour[header] for header in ("Main-d’œuvre", "Débours", "Reste à engager")] == [
        pytest.approx(1920),
        0,
        pytest.approx(1920),
    ]
    assert second["Reste à engager"] == pytest.approx(1920)
    # A disbursement is an amount: the coefficient of its task (1,02) does not apply to it.
    assert (purchase["Nature"], purchase["Type"], purchase["Service"]) == (
        "Fournitures",
        "Hors main-d’œuvre",
        None,
    )
    assert [purchase[header] for header in ("Taux horaire", "Main-d’œuvre", "Débours")] == [
        0,
        0,
        1200,
    ]
    assert (purchase["État"], purchase["Coefficient"]) == ("non démarrée", pytest.approx(1.02))
    assert purchase["Reste à engager"] == pytest.approx(1200)


@pytest.mark.story("US-3640")
def test_a_prepared_row_caches_the_empty_text_and_not_zero(content: bytes) -> None:
    prepared = _row(_cached(content, "SP-PRE"), 19)
    formulas = line_formulas("T")
    assert [prepared[header] for header in formulas if header != "Coefficient"] == [None] * (
        len(formulas) - 1
    )
    # The coefficient reads the task of the row, and gives 1 when it finds none.
    assert prepared["Coefficient"] == 1


@pytest.mark.story("US-3640")
def test_the_totals_the_header_and_the_summary_carry_their_values_without_a_recalculation(
    content: bytes,
) -> None:
    sheet = _cached(content, "SP-PRE")
    totals = _row(sheet, 29)
    assert [
        totals[header]
        for header in ("Montant budgété", "Réestimé à la revue précédente", "Jours restants")
    ] == [
        5672,
        7600,
        6,
    ]
    assert [totals[header] for header in ("Débours restant", "Main-d’œuvre", "Débours")] == [
        1200,
        pytest.approx(3840),
        1200,
    ]
    assert totals["Reste à engager"] == pytest.approx(5040)
    assert [sheet.cell(row, 2).value for row in range(4, 8)] == [
        pytest.approx(68567.6),
        21500,
        pytest.approx(5040),
        0,
    ]
    assert [sheet.cell(row, 2).value for row in range(9, 13)] == [
        pytest.approx(5040),
        pytest.approx(26540),
        pytest.approx(26540 - 68567.6),
        pytest.approx(21500 / 26540),
    ]
    summary = _cached(content, "Synthèse")
    # The row of the project, after the two subprojects and the lines outside any.
    assert [summary.cell(19, column).value for column in range(2, 8)] == [
        pytest.approx(92735.6),
        pytest.approx(29500),
        pytest.approx(17340),
        pytest.approx(46840),
        pytest.approx(46840 - 92735.6),
        pytest.approx(29500 / 46840),
    ]
    assert [summary.cell(19, column).value for column in range(8, 12)] == [
        pytest.approx(13440),
        pytest.approx(2400),
        pytest.approx(1500),  # the provisions of the risks, from the header of the tab
        pytest.approx(18),  # one column: 6 of the services, 12 outside any subproject
    ]
    assert summary["G18"].value == pytest.approx(4200 / 15300)


@pytest.mark.story("US-3640")
def test_the_formulas_stay_beside_the_values_they_cache(content: bytes) -> None:
    sheet = _open(content)["SP-PRE"]
    assert str(_row(sheet, 16)["Main-d’œuvre"]).startswith("=IF(")
    assert str(_row(sheet, 29)["Reste à engager"]).startswith("=SUBTOTAL(109,")
    assert sheet["B6"].value == "=SUBTOTAL(109,RAE_SP_PRE[[Reste à engager]])"
    assert str(sheet["B12"].value).startswith("=IF(")


@pytest.mark.story("US-3640")
def test_a_prepared_row_holds_a_value_for_each_formula_and_the_totals_are_the_layouts() -> None:
    assert set(EMPTY) >= set(line_formulas("T"))
    assert TOTALS is LAYOUT_TOTALS


def _days(content: bytes) -> list[list[Any]]:
    """Read « Jours » from its header row down, as a viewer that does not recalculate shows it."""
    sheet = load_workbook(BytesIO(content), data_only=True)["Jours"]
    rows = [[cell.value for cell in row] for row in sheet.iter_rows(min_row=4)]
    # The columns after « Part » are the hidden ones, a column of days per tab of lines.
    shown = rows[0].index("Part") + 1
    return [row[:shown] for row in rows]


def _alone(code: str, label: str, *lines: RemainingLine) -> RemainingTab:
    """Give a subproject with a task holding the lines."""
    task = _task("1", "Tâche", "started", *lines)
    return RemainingTab(code, label, D(0), D(0), D(0), (task,))


@pytest.mark.story("US-4030")
@pytest.mark.requirement("WF-INTF-0130-A")
def test_jours_follows_synthese_and_holds_a_row_per_role_under_its_code(content: bytes) -> None:
    assert _open(content).sheetnames[:3] == ["Synthèse", "Jours", "SP-PRE"]
    rows = _days(content)
    assert rows[0][:2] == ["Code comptable ou rôle", "Libellé"]
    # Every role of « Paramètres », its code above it, then the row of totals.
    assert [row[0] for row in rows[1:]] == [
        "I329",
        ARCH,
        "Développeur (DEV)",
        "I810",
        "Responsable d’affaire A1 (RA-A1)",
        "Total",
    ]
    assert rows[1][1] == "Ingénierie logicielle"
    assert [row[2] for row in rows[1:6]] == ["code", "rôle", "rôle", "code", "rôle"]


@pytest.mark.story("US-4030")
@pytest.mark.requirement("WF-INTF-0130-A")
def test_jours_columns_are_the_subprojects_and_outside_then_the_total_and_the_share(
    content: bytes,
) -> None:
    assert _days(content)[0][4:] == [
        "SP-PRE Prestations",
        "sp-pre Matériel",
        "Hors sous-projet",
        "Total",
        "Part",
    ]


@pytest.mark.story("US-4030")
@pytest.mark.requirement("WF-INTF-0130-A")
def test_jours_carries_its_days_without_a_recalculation(content: bytes) -> None:
    # ARCH-LOG 3 days and DEV 3 days in SP-PRE, RA-A1 12 days outside any subproject: 18 in all.
    by_name = {row[0]: row[4:] for row in _days(content)[1:]}
    assert by_name[ARCH] == [3, 0, 0, 3, pytest.approx(3 / 18)]
    assert by_name["Développeur (DEV)"] == [3, 0, 0, 3, pytest.approx(3 / 18)]
    assert by_name["I329"] == [6, 0, 0, 6, pytest.approx(6 / 18)]
    assert by_name["Responsable d’affaire A1 (RA-A1)"] == [0, 0, 12, 12, pytest.approx(12 / 18)]
    assert by_name["I810"] == by_name["Responsable d’affaire A1 (RA-A1)"]
    assert by_name["Total"] == [6, 0, 12, 18, 1]


@pytest.mark.story("US-4030")
@pytest.mark.requirement("WF-INTF-0130-A")
def test_jours_shows_the_same_total_as_the_summary(content: bytes) -> None:
    assert _cached(content, "Synthèse")["K19"].value == pytest.approx(18)
    assert _days(content)[-1][7] == pytest.approx(18)


@pytest.mark.story("US-4030")
@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_summary_holds_the_days_in_one_column_whatever_the_referential() -> None:
    labour = [
        Category(f"641{number:03d}", f"Catégorie {number}", "Main-d’œuvre", D(50))
        for number in range(1, 151)
    ]
    others = [
        Category("fo-APPA", "Appareillage", "Fournitures"),
        Category("PRV", "Provision pour risques", "Provisions pour risques"),
    ]
    roles = tuple(
        Role(code, f"Rôle {code}", "Service", accounting)
        for code, accounting in (
            ("RA-A1", "641002"),
            ("ARCH-LOG", "641001"),
            ("DEV", "641001"),
            ("TEST", "641002"),
            ("DOC", "641001"),
        )
    )
    content = write_workbook(_book(categories=(*labour, *others), roles=roles))
    headers = [str(cell.value) for cell in _open(content)["Synthèse"][15] if cell.value]
    assert len(headers) == 7 + 3 + 1
    assert headers[-1] == "Jours de main-d’œuvre"
    assert _cached(content, "Synthèse")["K19"].value == pytest.approx(18)
    # « Jours » holds the roles, under the two codes that carry them.
    assert [row[0] for row in _days(content)[1:] if row[2] == "code"] == ["641001", "641002"]


@pytest.mark.story("US-4030")
@pytest.mark.requirement("WF-INTF-0130-A")
def test_jours_formulas_read_the_tables_of_the_tabs_of_lines(content: bytes) -> None:
    sheet = _open(content)["Jours"]
    # The first role row is ARCH-LOG (row 6): a column per subproject sums the hidden columns of its
    # tab (after « Part »), which read each its table by the entry of the role, in column D.
    assert sheet["E6"].value == "=SUM(J6:J6)"
    assert sheet["F6"].value == "=SUM(K6:K6)"
    assert sheet["G6"].value == "=SUM(L6:L6)"
    assert sheet["J6"].value == (
        "=SUMIFS(RAE_SP_PRE[[Jours restants]],RAE_SP_PRE[[Rôle ou catégorie]],$D6)"
    )
    assert sheet["L6"].value == (
        "=SUMIFS(RAE_hors_sous_projet[[Jours restants]],"
        "RAE_hors_sous_projet[[Rôle ou catégorie]],$D6)"
    )
    assert sheet["D6"].value == "=" + ARCH
    assert sheet["E5"].value == "=SUM(E6:E7)"
    assert sheet["E10"].value == '=SUMIFS(E5:E9,$C$5:$C$9,"rôle")'
    assert sheet["H6"].value == "=SUM(E6:G6)"
    assert sheet["I6"].value == "=IF($H$10=0,0,H6/$H$10)"
    assert sheet.column_dimensions["J"].hidden
    assert not sheet.column_dimensions["I"].hidden
    # Every figure of a role, of a code and of the total is a formula: nothing is a constant.
    for row in range(5, 11):
        for column in range(5, 10):
            assert sheet.cell(row, column).data_type == "f"


@pytest.mark.story("US-4030")
@pytest.mark.requirement("WF-INTF-0130-A")
def test_jours_uses_only_the_functions_of_the_annex_and_opens_without_repair(
    content: bytes,
) -> None:
    sheet = _open(content)["Jours"]
    used = {
        name
        for row in sheet.iter_rows()
        for cell in row
        if cell.data_type == "f"
        for name in re.findall(r"([A-Z]+)\(", str(cell.value))
    }
    assert used == {"SUM", "SUMIFS", "IF"}
    assert workbook_problems(content) == []


@pytest.mark.story("US-4030")
@pytest.mark.requirement("WF-INTF-0130-A")
def test_roles_and_codes_without_days_are_hidden_by_a_filter_the_user_lifts() -> None:
    roles = (
        *_book().roles,
        Role("IDLE", "Rôle sans jours", "Ingénierie", "I555"),
        Role("OTHER", "Autre", "Ingénierie", "I329"),
    )
    categories = (*_book().categories, Category("I555", "Sans jours", "Main-d’œuvre", D(70)))
    sheet = _open(write_workbook(_book(roles=roles, categories=categories)))["Jours"]
    names = {str(sheet.cell(row, 1).value): row for row in range(5, sheet.max_row + 1)}
    assert {"Rôle sans jours (IDLE)", "Autre (OTHER)", "I555", "Total"} <= set(names)
    hidden = {name for name, row in names.items() if sheet.row_dimensions[row].hidden}
    assert hidden == {"Rôle sans jours (IDLE)", "Autre (OTHER)", "I555"}
    assert sheet.auto_filter.ref == "A4:I12"
    assert sheet.auto_filter.filterColumn[0].colId == 7
    assert not sheet.row_dimensions[names["Total"]].hidden


@pytest.mark.story("US-4030")
@pytest.mark.requirement("WF-INTF-0130-A")
def test_every_role_of_parameters_has_a_row_even_without_a_line_of_labour() -> None:
    purchase = _alone("SP-X", "Achats", _purchase("l-9"))
    content = write_workbook(_book(subprojects=(purchase,), outside=None))
    rows = _days(content)
    assert [row[0] for row in rows[1:]][:3] == ["I329", ARCH, "Développeur (DEV)"]
    assert [row[4:] for row in rows[1:]] == [[0, 0, 0, 0]] * 6
    assert workbook_problems(content) == []


@pytest.mark.story("US-4030")
@pytest.mark.requirement("WF-INTF-0130-A")
def test_outside_holds_no_day_when_the_lines_of_no_subproject_have_no_tab() -> None:
    # #5601: a group without a member is written « =0 », and tested.
    content = write_workbook(_book(outside=None))
    sheet = _open(content)["Jours"]
    assert sheet["G6"].value == "=0"
    assert sheet["E6"].value == "=SUM(J6:J6)"
    assert _days(content)[0][4:7] == ["SP-PRE Prestations", "sp-pre Matériel", "Hors sous-projet"]
    assert _days(content)[-1][4:] == [6, 0, 0, 6, 1]
    assert workbook_problems(content) == []


@pytest.mark.story("US-4030")
@pytest.mark.requirement("WF-INTF-0130-A")
def test_a_blank_revision_gives_a_jours_tab_with_its_total_only() -> None:
    content = write_workbook(_book(roles=(), subprojects=(), outside=None))
    assert [row[0] for row in _days(content)[1:]] == ["Total"]
    assert workbook_problems(content) == []


@pytest.mark.story("US-4030")
def test_the_criterion_of_a_role_is_compared_as_typed_in_jours() -> None:
    roles = (Role("A", "Qui? *", "Service", "I810"), Role("B", "Qui? 2", "Service", "I810"))
    both = _alone(
        "SP-X",
        "Lot",
        _labour("l-1", "A", quantity=D(2), hours=D(8)),
        _labour("l-2", "B", quantity=D(1), hours=D(8)),
    )
    content = write_workbook(_book(roles=roles, subprojects=(both,), outside=None))
    by_name = {row[0]: row[4:] for row in _days(content)[1:]}
    assert by_name["Qui? * (A)"] == [2, 0, 2, pytest.approx(2 / 3)]
    assert by_name["Qui? 2 (B)"] == [1, 0, 1, pytest.approx(1 / 3)]
    assert _open(content)["Jours"]["D6"].value == "=Qui~? ~* (A)"


@pytest.mark.story("US-4030")
@pytest.mark.requirement("WF-INTF-0130-A")
def test_a_subproject_named_jours_takes_a_number() -> None:
    named = _alone("Jours", "Les jours", _labour("l-1", "DEV"))
    content = write_workbook(_book(subprojects=(named,), outside=None))
    assert _open(content).sheetnames[:3] == ["Synthèse", "Jours", "Jours (2)"]
    sheet = _open(content)["Jours (2)"]
    assert (sheet["A1"].value, sheet["B1"].value) == ("Code du sous-projet", "Jours")
    assert _days(content)[0][4] == "Jours Les jours"
    assert layout_tab_names(["Jours"])["Jours"] == "Jours (2)"


@pytest.mark.story("US-4030")
@pytest.mark.requirement("WF-INTF-0130-A")
def test_the_format_version_stays_one_and_the_import_does_not_read_jours(content: bytes) -> None:
    summary = _open(content)["Synthèse"]
    assert (summary["B1"].value, summary["B2"].value) == ("Reste à engager", 1)
    read = read_remaining_workbook(content)
    assert "Jours" not in {line.sheet for line in read.lines}
    assert "Jours" not in read.heads
    assert "Jours" not in read.unread_sheets
    assert read.rejected == ()


@pytest.mark.story("US-4030")
@pytest.mark.requirement("WF-INTF-0130-A")
def test_no_formula_exceeds_the_limit_of_excel_whatever_the_number_of_subprojects() -> None:
    tabs = tuple(
        _alone(f"SP-{number}", f"Sous-projet {number}", _labour(f"l-{number}", "DEV"))
        for number in range(1, 101)
    )
    content = write_workbook(_book(subprojects=tabs, outside=None))
    book = _open(content)
    longest = max(
        len(str(cell.value))
        for sheet in book.worksheets
        for row in sheet.iter_rows()
        for cell in row
        if cell.data_type == "f"
    )
    assert longest < MAX_FORMULA
    assert _days(content)[-1][-2] == pytest.approx(100)


@pytest.mark.story("US-4030")
def test_the_days_of_an_entry_refuse_lines_and_entries_of_different_lengths() -> None:
    line = _labour("l-1", "DEV")
    figures = tab_figures({}, {}, [("", "Développeur (DEV)", line)], D(8))
    assert figures.days_of_entry("Développeur (DEV)") == 1
    assert figures.days_of_entry("Autre (X)") == 0
    drifted = replace(figures, entries=())
    with pytest.raises(ValueError, match="zip"):
        drifted.days_of_entry("Développeur (DEV)")
