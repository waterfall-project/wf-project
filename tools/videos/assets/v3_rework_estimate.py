# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""What the estimator does in Excel in video 3, replayed without Excel.

Usage: ``uv run --with openpyxl python -I v3_rework_estimate.py <export.xlsx> <out.xlsx>
<v3-lines.json>``.

Only the columns a person types in the tab of the lines are written (annex B of the
specification): a known line keeps its « ID ligne », an added line has none and takes one of the
empty rows of the Excel table, which already hold its formulas. The import accepts the workbook
openpyxl writes back.
"""

import json
import sys
from pathlib import Path

import openpyxl

SHEET = "Hors lot"
"""The tab of the lines: the only one, the imported tasks being attached to no lot."""


def main(source: str, target: str, specification: str) -> int:
    """Rework the exported estimate as the lines of the video say, and return 1 on a surprise."""
    lines = json.loads(Path(specification).read_text(encoding="utf-8"))
    book = openpyxl.load_workbook(source)
    sheet = book[SHEET]
    column = {cell.value: cell.column for cell in sheet[1]}
    last = max(
        int(table.ref.split(":")[1].lstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZ"))
        for table in sheet.tables.values()
    )
    free = None
    for row in range(2, last + 1):
        label = sheet.cell(row, column["Désignation"]).value
        if sheet.cell(row, column["Tâche"]).value is None and free is None:
            free = row
        for change in lines["modified"]:
            if label == change["label"]:
                cell = sheet.cell(row, column[change["column"]])
                if cell.value != change["before"]:
                    # The narration says the value before: another one is another set.
                    print(f"{label}: {cell.value!r}, not {change['before']!r}", file=sys.stderr)
                    return 1
                cell.value = change["value"]
    if free is None or free + len(lines["added"]) - 1 > last:
        print("no free row left in the table of the lines", file=sys.stderr)
        return 1
    for offset, (task, entry, quantity, hours, outlay, delay) in enumerate(lines["added"]):
        row = free + offset
        sheet.cell(row, column["Tâche"]).value = task
        sheet.cell(row, column["Rôle ou catégorie"]).value = entry
        sheet.cell(row, column["Quantité"]).value = quantity
        if hours is not None:
            sheet.cell(row, column["Heures"]).value = hours
        if outlay is not None:
            sheet.cell(row, column["Débours unitaire"]).value = outlay
        sheet.cell(row, column["Délai de paiement (j)"]).value = delay if delay is not None else 0
    book.save(target)
    added = len(lines["added"])
    print(
        f"{len(lines['modified'])} lines modified, {added} added, rows {free} to {free + added - 1}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
