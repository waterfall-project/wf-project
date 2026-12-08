# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The tab « Jours » of the workbook « Reste à engager »: what the tab by role is given to count.

A column per subproject and for « Hors sous-projet », a row per role of « Paramètres » under its
accounting code. The members of a column are its tab of lines, with a hidden column of its own that
reads its table (``role_tab`` lays them out, as for « Heures » of the estimate, US-4020). The days
are the cells « Jours restants », which the review types: no case of inclusion here. Pure: what it
needs comes in as parameters, so that the writer of the workbook does not hold it (US-4030, #5600).
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from waterfall.core.estimate.excel.role_tab import RoleFormats, RoleTab, role_blocks
from waterfall.core.estimate.remaining.excel.layout import OUTSIDE

if TYPE_CHECKING:
    from xlsxwriter.format import Format

    from waterfall.core.estimate.remaining.excel.figures import TabFigures
    from waterfall.core.estimate.remaining.excel.model import RemainingWorkbook

TITLE = "Jours restants de main-d’œuvre"
NOTE = (
    "Par rôle, sous son code comptable, selon les jours restants des onglets de lignes. Un filtre "
    "masque les rôles et les codes sans jours : le lever les montre tous. Ni lu à l’import. "
    "Les colonnes masquées au-delà de « Part » donnent les jours de chaque onglet."
)


@dataclass(frozen=True)
class DaysSources:
    """What the tab reads of the rest of the workbook: its tabs of lines, in the order of the tabs.

    ``titles`` heads the columns of the subprojects; the tab of the lines of no subproject, when
    ``outside`` says there is one, comes last in ``tables``, ``sheets`` and ``figures``.
    """

    titles: tuple[str, ...]
    outside: bool
    tables: tuple[str, ...]
    sheets: tuple[str, ...]
    figures: tuple[TabFigures, ...]


def days_tab(book: RemainingWorkbook, sources: DaysSources) -> RoleTab:
    """Describe « Jours »: a column per subproject and « Hors sous-projet », a row per role."""
    tables, figures = sources.tables, sources.figures

    def formula(member: int, criterion: str) -> str:
        table = tables[member]
        return f"SUMIFS({table}[[Jours restants]],{table}[[Rôle ou catégorie]],{criterion})"

    def value(member: int, entry: str) -> float:
        return figures[member].days_of_entry(entry)

    count = len(sources.titles)
    spans = [range(position, position + 1) for position in range(count)]
    spans.append(range(count, count + (1 if sources.outside else 0)))
    return RoleTab(
        f"{TITLE} — {book.project}",
        NOTE,
        "Code comptable ou rôle",
        (*sources.titles, OUTSIDE),
        tuple(spans),
        sources.sheets,
        role_blocks(book.roles, {category.code: category.label for category in book.categories}),
        formula,
        value,
    )


def days_formats(fmt: dict[str, Format]) -> RoleFormats:
    """Give the formats of the tab, from those of the workbook."""
    return RoleFormats(
        fmt["title"],
        fmt["note"],
        fmt["head"],
        fmt["left"],
        fmt["lot"],
        fmt["days"],
        fmt["lot_days"],
        fmt["days_bold"],
        fmt["percent"],
        fmt["lot_percent"],
        fmt["percent_bold"],
    )
