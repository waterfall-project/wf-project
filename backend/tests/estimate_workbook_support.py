# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the tests of the workbook of an estimate share (US-1550, US-3640, US-4020).

The estimate of the prototype of the specification, a line and a task to build others from, the
workbook read back with openpyxl, the checks of ``docs/spec/exemples/check_xlsx.py`` (declared
totals, formulas that read their own cell), and a row read as a viewer that does not recalculate
shows it.
"""

import re
import zipfile
from datetime import UTC, date, datetime
from decimal import Decimal
from io import BytesIO
from typing import Any

from lxml import etree
from openpyxl import Workbook, load_workbook
from openpyxl.utils.cell import (
    column_index_from_string,
    coordinate_from_string,
    get_column_letter,
    range_boundaries,
)

from waterfall.core.estimate.excel.model import (
    Category,
    Estimate,
    Line,
    Lot,
    Nature,
    Role,
    Subproject,
    Tab,
    Task,
)

D = Decimal
MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
NS = {"m": MAIN}
RELATIONSHIP = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
EXPORTED_AT = datetime(2026, 10, 22, 14, 5, tzinfo=UTC)
LITERAL = "=1+1 reste une désignation"


def make_line(lineage: str, **fields: Any) -> Line:
    """Write a line valid unless a test changes a field."""
    values: dict[str, Any] = {
        "role": None,
        "category": None,
        "label": "",
        "quantity": D(1),
        "hours": None,
        "disbursement": None,
        "payment_delay": None,
        "subproject": None,
        "amount": None,
    }
    return Line(lineage, **{**values, **fields})


def make_task(number: str, label: str, *lines: Line) -> Task:
    return Task(
        lineage=f"t-{number}",
        number=number,
        label=label,
        start=date(2026, 11, 2),
        end=date(2027, 3, 26),
        description=f"Description de {label}",
        lines=lines,
    )


def make_estimate(**changes: Any) -> Estimate:
    """Give the estimate of the prototype of the specification, as the tests read it."""
    package = Tab(
        "1.1",
        "Centrale et logiciel",
        "Centrale et logiciel",
        (
            make_task("1.1", "Centrale et logiciel"),
            make_task(
                "1.1.1",
                "Management",
                make_line(
                    "l-1",
                    role="RA-A1",
                    quantity=D(5),
                    hours=D("7.4"),
                    subproject="SP-PRE",
                    amount=D("3700.00"),
                ),
            ),
            make_task(
                "1.1.3",
                "Carte d’interface",
                make_line(
                    "l-2",
                    category="fo-AINT",
                    quantity=D(5),
                    disbursement=D(20),
                    payment_delay=30,
                    subproject="SP-MAT",
                    label="Détecteurs",
                    amount=D("100.00"),
                ),
                make_line(
                    "l-3",
                    category="PRV",
                    label="Provision — Retard",
                    disbursement=D(1500),
                    amount=D("1500.00"),
                ),
            ),
        ),
    )
    own = Tab(
        "1",
        "Contrôle d’accès",
        "Contrôle d’accès, hors postes",
        (
            make_task(
                "1.3",
                "Revue de conception",
                make_line(
                    "l-4", role="ARCH-LOG", quantity=D(3), hours=D("7.4"), amount=D("1776.00")
                ),
            ),
        ),
    )
    outside = Tab(
        "",
        "Hors lot",
        "Hors lot",
        (
            make_task(
                "3",
                "Gestion de projet",
                make_line("l-5", role="RA-A1", quantity=D(20), hours=D("7.4"), label=LITERAL),
            ),
        ),
    )
    values: dict[str, Any] = {
        "company": "Exemple Industrie",
        "client": "Client Exemple",
        "project": "AFF-2026-014 Contrôle d’accès du site de Lyon",
        "revision": "Chiffrage v2 (en cours)",
        "structure": "Structure principale",
        "reference_year": 2026,
        "currency": "EUR",
        "exported_at": EXPORTED_AT,
        "natures": (
            Nature("Main-d’œuvre", "labour"),
            Nature("Fournitures", "disbursement"),
            Nature("Provisions pour risques", "provision"),
        ),
        "categories": (
            Category("I810", "Gestion d’affaires", "Main-d’œuvre", D(100)),
            Category("I329", "Ingénierie logicielle", "Main-d’œuvre", D(80)),
            Category("fo-AINT", "Anti-intrusion", "Fournitures"),
            Category("PRV", "Provision pour risques", "Provisions pour risques"),
        ),
        "roles": (
            Role("RA-A1", "Responsable d’affaire A1", "Affaires > Activité 1", "I810"),
            Role("ARCH-LOG", "Architecte logiciel", "Ingénierie > Logiciel", "I329"),
        ),
        "subprojects": (Subproject("SP-MAT", "Matériel"), Subproject("SP-PRE", "Prestations")),
        "lots": (Lot("1", "Contrôle d’accès", (package, own)),),
        "outside_lot": outside,
    }
    values.update(changes)
    return Estimate(**values)


def open_workbook(content: bytes) -> Workbook:
    return load_workbook(BytesIO(content))


def workbook_problems(content: bytes) -> list[str]:
    """Run the checks of ``check_xlsx.py``: declared totals, formulas reading their own cell."""
    archive = zipfile.ZipFile(BytesIO(content))
    book = etree.fromstring(archive.read("xl/workbook.xml"))
    rels = etree.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    target = {rel.get("Id"): str(rel.get("Target")) for rel in rels}
    problems: list[str] = []
    for sheet in book.findall("m:sheets/m:sheet", NS):
        name, path = sheet.get("name"), "xl/" + target[sheet.get(RELATIONSHIP)]
        xml = archive.read(path)
        rels_path = path.replace("worksheets/", "worksheets/_rels/") + ".rels"
        if rels_path in archive.namelist():
            for rel in etree.fromstring(archive.read(rels_path)):
                if str(rel.get("Target")).startswith("../tables/"):
                    table = archive.read("xl/tables/" + str(rel.get("Target")).split("/")[-1])
                    problems += totals_problems(str(name), table, xml)
        problems += circular_problems(str(name), xml)
    return problems


def totals_problems(name: str, table_xml: bytes, sheet_xml: bytes) -> list[str]:
    table = etree.fromstring(table_xml)
    if table.get("totalsRowCount") != "1":
        return []
    cells = {str(cell.get("r")): cell for cell in etree.fromstring(sheet_xml).iter(f"{{{MAIN}}}c")}
    first, _, _, last = range_boundaries(str(table.get("ref")))
    assert first is not None
    assert last is not None
    problems: list[str] = []
    for position, column in enumerate(table.findall("m:tableColumns/m:tableColumn", NS)):
        cell = cells.get(f"{get_column_letter(first + position)}{last}")
        has_formula = cell is not None and cell.find("m:f", NS) is not None
        declared = column.get("totalsRowFunction")
        if has_formula and not declared:
            problems.append(f"{name}: formula of total not declared in column {position}")
        if declared and not has_formula:
            problems.append(f"{name}: total declared without a formula in column {position}")
    return problems


def circular_problems(name: str, sheet_xml: bytes) -> list[str]:
    problems: list[str] = []
    for cell in etree.fromstring(sheet_xml).iter(f"{{{MAIN}}}c"):
        formula = cell.find("m:f", NS)
        if formula is None or not formula.text:
            continue
        ref = str(cell.get("r"))
        letters, row = coordinate_from_string(ref)
        column = column_index_from_string(letters)
        text = re.sub(
            r"'[^']*'![$A-Z0-9:]+|[A-Za-z_]+!\$?[A-Z]+\$?\d+(:\$?[A-Z]+\$?\d+)?", "", formula.text
        )
        for found in re.finditer(r"\$?([A-Z]{1,3})\$?(\d+)(?::\$?([A-Z]{1,3})\$?(\d+))?", text):
            left, top = column_index_from_string(found.group(1)), int(found.group(2))
            right, bottom = (
                (column_index_from_string(found.group(3)), int(found.group(4)))
                if found.group(3)
                else (left, top)
            )
            if left <= column <= right and top <= row <= bottom:
                problems.append(f"{name}!{ref}: reads its own cell: {formula.text}")
    return problems


def cached_summary(content: bytes, name: str, row: int) -> list[Any]:
    """Read the values of a row of « Devis » or « Présentation », from the first column."""
    return [cell.value for cell in load_workbook(BytesIO(content), data_only=True)[name][row]]
