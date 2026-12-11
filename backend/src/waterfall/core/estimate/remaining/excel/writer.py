# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The workbook « Reste à engager » of annex B, written from a revision in memory (US-1630/L1).

Pure: a ``RemainingWorkbook`` in, the bytes of an ``.xlsx`` out, with XlsxWriter, without a
database, a clock or a language. The design follows the prototype of the specification
(``docs/spec/exemples/prototype_rae.py``): « Synthèse », a tab of lines per subproject and one
for the lines outside any, « Tâches » and « Paramètres ». A text typed is written as a text —
never as a formula, never as a link — and only the formulas written here are formulas.
"""

import re
from dataclasses import dataclass, replace
from decimal import Decimal
from importlib.resources import files
from io import BytesIO
from typing import TYPE_CHECKING, Any

import xlsxwriter
from xlsxwriter.utility import xl_col_to_name, xl_rowcol_to_cell

from waterfall.core.estimate.excel.figures import reference_index
from waterfall.core.estimate.excel.model import KIND_NAMES, KIND_ORDER, LABOUR, PROVISION
from waterfall.core.estimate.excel.role_tab import write_role_tab
from waterfall.core.estimate.excel.writer import LOGO, PACKAGE
from waterfall.core.estimate.remaining.excel import layout
from waterfall.core.estimate.remaining.excel.days_tab import DaysSources, days_formats, days_tab
from waterfall.core.estimate.remaining.excel.figures import (
    EMPTY,
    Indicators,
    TabFigures,
    indicators,
    tab_figures,
    task_facts,
)
from waterfall.core.estimate.remaining.excel.layout import (
    COLUMNS,
    HEADERS,
    INDEX,
    PARAMETERS,
    SUMMARY,
    TASKS,
    entry,
    quote,
    sheet_ref,
)
from waterfall.core.estimate.remaining.excel.model import RemainingTab, remaining_days

if TYPE_CHECKING:
    from xlsxwriter.format import Format
    from xlsxwriter.worksheet import Worksheet

    from waterfall.core.estimate.remaining.excel.model import (
        RemainingLine,
        RemainingTask,
        RemainingWorkbook,
    )

ZERO = Decimal(0)


@dataclass(frozen=True)
class _Labels:
    """The label of every role and of every category, by code, each kind apart (#2752).

    A code of a role is unique among the roles, an accounting code among the categories, not
    between them: one index would give a category the label of a role of the same code.
    """

    roles: dict[str, str]
    categories: dict[str, str]


@dataclass(frozen=True)
class _Context:
    """What the sheets share: the revision, its tabs with their names, the formats."""

    book: RemainingWorkbook
    tabs: tuple[RemainingTab, ...]
    sheets: tuple[str, ...]
    tables: tuple[str, ...]
    fmt: dict[str, Format]
    labels: _Labels
    figures: tuple[TabFigures, ...]  # the value of each formula of a tab, in the order of the tabs


@dataclass(frozen=True)
class _Cells:
    """The cells of a tab that the summary reads, as formulas without the sign ``=``."""

    budget: str
    actual: str
    remaining: str
    projection: str
    gap: str
    progress: str
    by_nature: tuple[str, ...]
    days: str
    values: tuple[float | str, ...]  # what the formulas of the row give, from « Budget » on


def _title(tab: RemainingTab) -> str:
    return f"{tab.code} {tab.label}".strip() or layout.OUTSIDE


def _task_entry(task: RemainingTask) -> str:
    return f"{task.number} {task.label}"


def _table_names(tabs: tuple[RemainingTab, ...]) -> tuple[str, ...]:
    """Name the table of each tab of lines from its code, unique without regard to case."""
    names: list[str] = []
    for tab in tabs:
        base = "RAE_" + (re.sub(r"\W", "_", tab.code) if tab.code else "hors_sous_projet")
        name, count = base, 1
        while name.lower() in {other.lower() for other in names}:
            count += 1
            name = f"{base}_{count}"
        names.append(name)
    return tuple(names)


def _reference_rows(book: RemainingWorkbook) -> list[list[Any]]:
    """Give the rows of the table of the reference: roles, then categories, by type."""
    kinds = {nature.name: KIND_NAMES[nature.kind] for nature in book.natures}
    categories = {category.code: category for category in book.categories}
    rows: list[list[Any]] = []
    for role in book.roles:
        category = categories[role.category]
        kind = kinds[category.nature]
        rows.append(
            [
                entry(role.label, role.code),
                "Rôle",
                role.code,
                role.label,
                role.department,
                category.nature,
                kind,
                category.code,
                category.hourly_rate,
            ]
        )
    rows.extend(
        [
            entry(category.label, category.code),
            "Catégorie",
            category.code,
            category.label,
            "",
            category.nature,
            kinds[category.nature],
            category.code,
            None,
        ]
        for category in book.categories
        if kinds[category.nature] != LABOUR
    )
    rows.sort(key=lambda row: KIND_ORDER[row[6]])
    return rows


def _padded(rows: list[list[Any]], width: int) -> list[list[Any]]:
    """Give a table a row at least: an empty list of rows gets a blank one."""
    return rows or [[None] * width]


def _write_parameters(sheet: Worksheet, ctx: _Context) -> str:
    """Write « Paramètres »: the reference and the hours per day; give the list of choice."""
    book, fmt = ctx.book, ctx.fmt
    book_note = "Référentiel de la révision : écrit par l’export, ignoré à l’import."
    sheet.write("A1", book_note, fmt["bold"])
    sheet.write("A2", "Heures par jour")
    sheet.write_number("B2", float(book.hours_per_day))
    sheet.write_comment("B2", "Constante de l’installation : les jours restants s’y mesurent.")
    sheet.protect("", {"autofilter": True, "sort": True})
    rows = _reference_rows(book)
    first = 3
    sheet.add_table(
        first,
        0,
        first + len(_padded(rows, 1)),
        len(layout.REFERENCE_HEADERS) - 1,
        {
            "name": "Referentiel",
            "data": _padded(rows, len(layout.REFERENCE_HEADERS)),
            "style": layout.TABLE_STYLE,
            "columns": [{"header": header} for header in layout.REFERENCE_HEADERS],
        },
    )
    for index, width in enumerate(layout.REFERENCE_WIDTHS):
        sheet.set_column(index, index, width)
    # A provision is never typed: it is written by the marking of a risk.
    chosen = max(1, sum(1 for row in rows if row[6] != PROVISION))
    return f"='{PARAMETERS}'!$A${first + 2}:$A${first + 1 + chosen}"


def _write_tasks(sheet: Worksheet, ctx: _Context) -> tuple[str, ...]:
    """Write « Tâches »; give, for each tab of lines, the list of choice of its tasks.

    Every tab offers every task not completed, not only those it bears a line of (#2834): the
    list of each is the whole table.
    """
    sheet.write("A1", "Tâches non terminées : la liste de chaque onglet.", ctx.fmt["bold"])
    top = 3
    rows: list[list[Any]] = [
        [
            _task_entry(task),
            task.lineage,
            layout.STATES[task.state],
            float(task.inflation),
            task.description,
        ]
        for task in ctx.book.tasks
    ]
    whole = f"='{TASKS}'!$A${top + 2}:$A${top + 1 + max(1, len(rows))}"
    ranges = [whole for _ in ctx.tabs]
    sheet.add_table(
        top,
        0,
        top + len(_padded(rows, 1)),
        len(layout.TASK_HEADERS) - 1,
        {
            "name": "Taches",
            "data": _padded(rows, len(layout.TASK_HEADERS)),
            "style": layout.TABLE_STYLE,
            "columns": [{"header": header} for header in layout.TASK_HEADERS],
        },
    )
    for index, width in enumerate(layout.TASK_WIDTHS):
        sheet.set_column(index, index, width)
    sheet.protect("", {"autofilter": True, "sort": True})
    return tuple(ranges)


def _line_entry(labels: _Labels, line: RemainingLine) -> str:
    """Give the text of the list of choice that designates the role or the category of a line."""
    if line.role is not None:
        return entry(labels.roles[line.role], line.role)
    code = line.category or ""
    return entry(labels.categories[code], code)


def _tab_figures(book: RemainingWorkbook, labels: _Labels) -> tuple[TabFigures, ...]:
    """Give the value of each formula of each tab: the lookups read the reference, not the sheet."""
    reference = reference_index(_reference_rows(book))
    facts = task_facts(book.tasks, _task_entry)
    tabs = (*book.subprojects, *((book.outside,) if book.outside is not None else ()))
    return tuple(
        tab_figures(
            reference,
            facts,
            (
                (_task_entry(task), _line_entry(labels, line), line)
                for task in tab.tasks
                for line in task.lines
            ),
            book.hours_per_day,
        )
        for tab in tabs
    )


def _line_row(ctx: _Context, task: RemainingTask, line: RemainingLine) -> list[Any]:
    """Give the cells a line writes; the calculated columns stay empty."""
    labour = line.role is not None
    values: dict[str, Any] = {
        "Tâche": _task_entry(task),
        "Rôle ou catégorie": _line_entry(ctx.labels, line),
        "Désignation": line.label or None,
        "Budget": line.budget,
        "Reste précédent": line.previous,
        "ID ligne": line.lineage,
    }
    if labour:
        values["Jours restants"] = remaining_days(line.quantity, line.hours, ctx.book.hours_per_day)
    else:
        values["Débours restant"] = line.reestimated_amount
    return [values.get(header) for header in HEADERS]


def _column_specs(
    ctx: _Context, table: str, figures: TabFigures, formulas: dict[str, str]
) -> list[dict[str, Any]]:
    """Give the columns of the table of lines: formats, formulas, declared totals."""
    fmt = ctx.fmt
    columns: list[dict[str, Any]] = []
    for header in HEADERS:
        spec: dict[str, Any] = {"header": header, "header_format": fmt["head"]}
        if header in formulas:
            spec["formula"] = formulas[header]
            spec["format"] = fmt["grey_money"] if header in layout.MONEY_FORMULAS else fmt["grey"]
        elif header in layout.GREY_MONEY:
            spec["format"] = fmt["grey_money"]
        elif header == "ID ligne":
            spec["format"] = fmt["grey"]
        elif header == "Jours restants":
            spec["format"] = fmt["days"]
        elif header == "Débours restant":
            spec["format"] = fmt["money"]
        else:
            spec["format"] = fmt["text"]
        if header in layout.TOTALS:
            # Declared in the table (Excel repairs a total it does not find), and naming the table:
            # LibreOffice does not read the short form « [Column] » that "sum" would write.
            spec["total_function"] = f"=SUBTOTAL(109,{table}[[{header}]])"
            spec["total_value"] = figures.totals[header]
        columns.append(spec)
    columns[0]["total_string"] = "Total"
    return columns


def _write_band(
    sheet: Worksheet, row: int, columns: tuple[int, int], text: str, style: Format
) -> None:
    """Write a title over columns: merged when it spans several, as the prototype does."""
    first, last = columns
    if last > first:
        sheet.merge_range(row, first, row, last, text, style)
    else:
        sheet.write(row, first, text, style)


def _write_head(sheet: Worksheet, tab: RemainingTab, fmt: dict[str, Format]) -> None:
    """Write the head of a tab: the code of its subproject, which the import designates it by.

    A1 says what B1 holds, as text whatever the code (``write_string``: « 10001 » stays a text),
    the label of the subproject after it (never empty: the base refuses a blank one); the tab of
    the lines of none says « Hors sous-projet » and holds no code (``layout.CODE_LABEL``).
    """
    if tab.code == layout.OUTSIDE_KEY:
        sheet.write_string("A1", layout.OUTSIDE, fmt["title"])
        return
    sheet.write_string("A1", layout.CODE_LABEL, fmt["bold"])
    sheet.write_string(layout.CODE_CELL, tab.code, fmt["title"])
    sheet.write_string(layout.LABEL_CELL, tab.label, fmt["left"])


def _write_header(
    sheet: Worksheet, ctx: _Context, tab: RemainingTab, table: str, shown: Indicators
) -> dict[str, str]:
    """Write the header of a tab: its amounts and its indicators; give their cells."""
    fmt, values = ctx.fmt, shown.values
    _write_head(sheet, tab, fmt)
    sheet.write(
        "A2",
        f"Revue du {ctx.book.review_date.isoformat()} — une ligne par rôle ou par débours, comme "
        f"au devis. La main-d’œuvre se saisit en jours de {ctx.book.hours_per_day.normalize():f} "
        "heures, un débours en montant.",
        fmt["note"],
    )
    cells: dict[str, str] = {}
    amounts = (
        ("Budget du sous-projet", tab.budget, "budget"),
        ("Coûts réels imputés", tab.actual_costs, "actual"),
        ("Reste à engager du tableau", f"=SUBTOTAL(109,{table}[[Reste à engager]])", "table"),
        ("Provisions des risques identifiés", tab.provisions, "provisions"),
    )
    for offset, (label, value, key) in enumerate(amounts):
        sheet.write(3 + offset, 0, label)
        if isinstance(value, str):
            sheet.write_formula(3 + offset, 1, value, fmt["money"], values[key])
        else:
            sheet.write_number(3 + offset, 1, float(value), fmt["money"])
        cells[key] = xl_rowcol_to_cell(3 + offset, 1, row_abs=True, col_abs=True)
    indicators = (
        ("Reste à engager", "={table}+{provisions}", "money_bold", "remaining"),
        ("Projection (coûts réels + reste)", "={actual}+{remaining}", "money_bold", "projection"),
        ("Écart au budget", "={projection}-{budget}", "money_bold", "gap"),
        (
            "Avancement financier",
            '=IF({projection}=0,"non calculable",{actual}/{projection})',
            "percent",
            "progress",
        ),
    )
    for offset, (label, formula, style, key) in enumerate(indicators):
        row = 4 + len(amounts) + offset
        sheet.write(row, 0, label, fmt["bold"])
        sheet.write_formula(row, 1, formula.format(**cells), fmt[style], values[key])
        cells[key] = xl_rowcol_to_cell(row, 1, row_abs=True, col_abs=True)
    return cells


def _write_tab(
    sheet: Worksheet, ctx: _Context, position: int, roles_list: str, tasks_list: str
) -> _Cells:
    """Write a tab of lines: its header, its table with the total row, its lists."""
    tab, table, name = ctx.tabs[position], ctx.tables[position], ctx.sheets[position]
    fmt, top, figures = ctx.fmt, layout.TABLE_ROW, ctx.figures[position]
    shown = indicators(tab, figures)
    cells = _write_header(sheet, ctx, tab, table, shown)
    _write_band(
        sheet,
        top - 1,
        (INDEX["Jours restants"], INDEX["Débours restant"]),
        f"Reste au {ctx.book.review_date.isoformat()}",
        fmt["band"],
    )
    data = [_line_row(ctx, task, line) for task in tab.tasks for line in task.lines]
    data += [[None] * len(HEADERS) for _ in range(layout.PREPARED)]
    formulas = layout.line_formulas(table)
    columns = _column_specs(ctx, table, figures, formulas)
    sheet.add_table(
        top,
        0,
        top + len(data) + 1,
        len(HEADERS) - 1,
        {
            "name": table,
            "data": data,
            "columns": columns,
            "total_row": True,
            "style": layout.LINES_STYLE,
        },
    )
    # The formulas stay, each with the value it gives: a spreadsheet that does not recalculate
    # shows them (#4317). The prepared rows give the empty text, not 0.
    formats = {column["header"]: column["format"] for column in columns}
    for row, values in enumerate((*figures.lines, *([EMPTY] * layout.PREPARED)), start=top + 1):
        for header, formula in formulas.items():
            sheet.write_formula(row, INDEX[header], formula, formats[header], values[header])
    for header, source, message in (
        ("Tâche", tasks_list, "Choisis une tâche non terminée (onglet Tâches)."),
        ("Rôle ou catégorie", roles_list, "Choisis un rôle ou une catégorie du référentiel."),
    ):
        sheet.data_validation(
            top + 1,
            INDEX[header],
            top + layout.VALIDATED_ROWS,
            INDEX[header],
            {"validate": "list", "source": source, "error_title": header, "error_message": message},
        )
    for header in ("Jours restants", "Débours restant"):
        sheet.data_validation(
            top + 1,
            INDEX[header],
            top + layout.VALIDATED_ROWS,
            INDEX[header],
            {
                "validate": "decimal",
                "criteria": ">=",
                "value": 0,
                "error_message": "Un reste à engager est un nombre positif ou nul.",
            },
        )
    first_hidden = INDEX["Type"]
    for index, (_, width) in enumerate(COLUMNS):
        if index >= first_hidden:
            sheet.set_column(index, index, width, None, {"level": 1, "hidden": True})
        else:
            sheet.set_column(index, index, width)
    sheet.freeze_panes(top + 1, 1)
    sheet.set_landscape()
    sheet.fit_to_pages(1, 0)
    sheet.write(
        top + len(data) + 3,
        0,
        "Les tâches terminées ne sont pas dans le fichier. Une tâche dont tout le reste vaut zéro "
        "est terminée à la date de la revue.",
        fmt["note"],
    )
    return _cells_of(ctx, (name, table), cells, (shown, figures))


def _cells_of(
    ctx: _Context,
    tab: tuple[str, str],
    cells: dict[str, str],
    shown: tuple[Indicators, TabFigures],
) -> _Cells:
    """Give what the summary reads of a tab: its indicators and its breakdown."""
    sheet, table = tab
    indicator, figures = shown

    def read(key: str) -> str:
        return f"{sheet_ref(sheet)}!{cells[key]}"

    by_nature = tuple(
        read("provisions")
        if nature.kind == "provision"
        else f"SUMIFS({table}[[Reste à engager]],{table}[[Nature]],{quote(nature.name)})"
        for nature in ctx.book.natures
    )
    # Days exist on role lines only (a category line has none, see figures.py), so this sum equals
    # the total of « Jours », which counts the lines whose entry is a role.
    days = f"SUM({table}[[Jours restants]])"
    keys = ("budget", "actual", "remaining", "projection", "gap", "progress")
    values = (
        *(indicator.values[key] for key in keys),
        *(
            indicator.values["provisions"]
            if nature.kind == "provision"
            else figures.remaining_of(nature.name)
            for nature in ctx.book.natures
        ),
        figures.totals["Jours restants"],
    )
    return _Cells(
        read("budget"),
        read("actual"),
        read("remaining"),
        read("projection"),
        read("gap"),
        read("progress"),
        by_nature,
        days,
        values,
    )


def _days_sources(ctx: _Context) -> DaysSources:
    """Give « Jours » its tabs of lines: the subprojects, then the outside tab when there is one."""
    book = ctx.book
    return DaysSources(
        tuple(_title(tab) for tab in book.subprojects),
        book.outside is not None,
        ctx.tables,
        ctx.sheets,
        ctx.figures,
    )


def _write_summary(sheet: Worksheet, ctx: _Context, cells: list[_Cells], mention: str) -> None:
    """Write « Synthèse »: format and version, the project, then the subprojects and the project."""
    book, fmt = ctx.book, ctx.fmt
    sheet.write("A1", "Format")
    sheet.write("B1", layout.FORMAT_NAME)
    sheet.write("A2", "Version")
    sheet.write_number("B2", layout.FORMAT_VERSION, fmt["left"])
    sheet.write_comment("A1", "Format et version, lus à l’import (annexe B) : ne pas modifier.")
    logo = BytesIO(files(PACKAGE).joinpath(*LOGO).read_bytes())
    sheet.insert_image(
        "E1",
        "waterfall_logo.png",
        {
            "image_data": logo,
            "x_scale": 0.2,
            "y_scale": 0.2,
            "y_offset": 4,
            "object_position": 3,
            "description": "Waterfall",
        },
    )
    sheet.write("A4", book.project, fmt["title"])
    if book.activity is not None:
        # Row 5, after the project: the facts below keep their cells, the review date in B9.
        sheet.write("A5", "Activité", fmt["bold"])
        sheet.write("B5", book.activity, fmt["left"])
    # The facts of the project, in the order of annex B: the date of the review falls in the
    # cell the import reads (B9, #2702).
    facts = (
        ("Entreprise", book.company),
        ("Client", book.client),
        ("Révision", book.revision),
        ("Revue du", book.review_date.isoformat()),
        ("Structure", book.structure),
        ("Devise", book.currency),
    )
    for offset, (key, value) in enumerate(facts):
        sheet.write(layout.FACTS_ROW + offset, 0, key, fmt["bold"])
        sheet.write(layout.FACTS_ROW + offset, 1, value, fmt["left"])
    top = layout.FACTS_ROW + len(facts) + 1 + 2
    natures = [nature.name for nature in book.natures]
    headers = [
        "Sous-projet",
        "Budget",
        "Coûts réels",
        "Reste à engager",
        "Projection",
        "Écart au budget",
        "Avancement financier",
        *(f"Reste — {name}" for name in natures),
        "Jours de main-d’œuvre",
    ]
    last = len(headers) - 1
    _write_band(
        sheet,
        top - 1,
        (layout.BREAKDOWN_COLUMN, last),
        "Ventilation du reste à engager",
        fmt["band"],
    )
    sheet.write_row(top, 0, headers, fmt["head"])
    sheet.set_row(top, 30, fmt["head"])
    for offset, (tab, read) in enumerate(zip(ctx.tabs, cells, strict=True)):
        row = top + 1 + offset
        sheet.write(row, 0, _title(tab))
        for column, source in enumerate(
            (read.budget, read.actual, read.remaining, read.projection, read.gap), 1
        ):
            sheet.write_formula(row, column, f"={source}", fmt["money"], read.values[column - 1])
        sheet.write_formula(
            row,
            layout.PROGRESS_COLUMN,
            f"={read.progress}",
            fmt["percent"],
            read.values[layout.PROGRESS_COLUMN - 1],
        )
        for column, source in enumerate(read.by_nature, layout.BREAKDOWN_COLUMN):
            sheet.write_formula(row, column, f"={source}", fmt["money"], read.values[column - 1])
        sheet.write_formula(row, last, f"={read.days}", fmt["days"], read.values[last - 1])
    total = top + 1 + len(ctx.tabs)
    sums = [0.0] + [
        0.0
        if column == layout.PROGRESS_COLUMN
        else sum(float(read.values[column - 1]) for read in cells)
        for column in range(1, last + 1)
    ]
    sheet.write(total, 0, "Projet", fmt["bold"])
    for column in range(1, last + 1):
        if column == layout.PROGRESS_COLUMN:
            progress = f'=IF(E{total + 1}=0,"non calculable",C{total + 1}/E{total + 1})'
            shown = "non calculable" if sums[4] == 0 else sums[2] / sums[4]
            sheet.write_formula(total, column, progress, fmt["percent_bold"], shown)
            continue
        letter = xl_col_to_name(column)
        style = fmt["days_bold"] if column == last else fmt["money_bold"]
        sheet.write_formula(
            total, column, f"=SUM({letter}{top + 2}:{letter}{total})", style, sums[column]
        )
    sheet.write(
        total + 2,
        0,
        "Écart signé dans le sens de la dérive : positif quand le sous-projet coûte plus que son "
        "budget (WF-RAE-0020). Avancement financier : coûts réels sur projection (WF-IND-0040).",
        fmt["note"],
    )
    sheet.write(total + 4, 0, mention, fmt["small"])
    sheet.set_column(0, 0, 30)
    sheet.set_column(1, last, 15)
    sheet.print_area(0, 0, total + 4, last)
    sheet.set_landscape()
    sheet.fit_to_pages(1, 1)


def _context(book: RemainingWorkbook, workbook: xlsxwriter.Workbook) -> _Context:
    tabs = (*book.subprojects, *((book.outside,) if book.outside is not None else ()))
    names = layout.tab_names(tab.code for tab in book.subprojects)
    sheets = tuple(names[tab.code] for tab in tabs)
    labels = _Labels(
        {role.code: role.label for role in book.roles},
        {category.code: category.label for category in book.categories},
    )
    return _Context(
        book,
        tabs,
        sheets,
        _table_names(tabs),
        layout.text_formats(workbook, book.currency),
        labels,
        _tab_figures(book, labels),
    )


def write_workbook(book: RemainingWorkbook) -> bytes:
    """Write the workbook « Reste à engager » of a revision; no tab at all gives the blank model.

    A text typed is a text: ``strings_to_formulas`` and ``strings_to_urls`` are off. The instant
    of the export is the one the revision carries, in the properties as in the footer, so that the
    same revision gives the same workbook.
    """
    if book.hours_per_day <= 0:
        msg = "the hours per day must be positive"
        raise ValueError(msg)
    if not book.subprojects and book.outside is None:
        book = replace(book, outside=RemainingTab("", "", ZERO, ZERO, ZERO, ()))
    buffer = BytesIO()
    workbook = xlsxwriter.Workbook(
        buffer,
        {
            "in_memory": True,
            "strings_to_formulas": False,
            "strings_to_urls": False,
            "remove_timezone": True,
        },
    )
    workbook.set_properties(
        {
            "title": f"Reste à engager — {book.project}",
            "author": "Waterfall",
            "created": book.exported_at,
        }
    )
    workbook.set_calc_mode("auto")
    workbook.define_name(layout.HOURS_PER_DAY, f"={layout.HOURS_PER_DAY_CELL}")
    ctx = _context(book, workbook)
    summary = workbook.add_worksheet(SUMMARY)
    days = workbook.add_worksheet(layout.DAYS)
    sheets = [workbook.add_worksheet(name) for name in ctx.sheets]
    tasks = workbook.add_worksheet(TASKS)
    parameters = workbook.add_worksheet(PARAMETERS)
    roles_list = _write_parameters(parameters, ctx)
    lists = _write_tasks(tasks, ctx)
    cells = [
        _write_tab(sheet, ctx, position, roles_list, lists[position])
        for position, sheet in enumerate(sheets)
    ]
    write_role_tab(days, days_tab(book, _days_sources(ctx)), days_formats(ctx.fmt))
    mention, footer = layout.footers(book)
    _write_summary(summary, ctx, cells, mention)
    for sheet in workbook.worksheets():
        sheet.set_footer(f"&L&8{footer}&R&8Page &P / &N")
    summary.activate()
    workbook.close()
    return buffer.getvalue()
