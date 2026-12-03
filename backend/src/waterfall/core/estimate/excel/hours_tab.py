# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The tab « Heures » of the workbook « Devis »: what the tab by role is given to count (US-4020).

A column per lot and for « Hors lot », a row per role of « Paramètres » under its accounting code.
The members of a lot are its tabs of lines, each with a hidden column of its own that reads its
table and the case « Inclus » of « Devis »: the column of the lot sums them, so that its formula
holds one range, never a term per tab, and stays under the 8 192 characters Excel admits. Pure:
what it needs comes in as parameters, so that the writer of the workbook does not hold it.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from waterfall.core.estimate.excel.figures import role_codes
from waterfall.core.estimate.excel.names import list_entry
from waterfall.core.estimate.excel.role_tab import CodeBlock, RoleFormats, RoleTab

if TYPE_CHECKING:
    from xlsxwriter.format import Format

    from waterfall.core.estimate.excel.figures import TabFigures
    from waterfall.core.estimate.excel.model import Estimate


@dataclass(frozen=True)
class HoursSources:
    """What the tab reads of the rest of the workbook: « Devis », the name of « Hors lot »."""

    summary: str  # the name of the tab « Devis »
    outside: str  # the header of the column of the lines outside any lot
    tab_rows: tuple[int, ...]  # the row of each tab of lines in « Devis », in the order of the tabs
    categories: dict[str, str]  # the label of each accounting code


def hours_tab(
    estimate: Estimate,
    tables: tuple[str, ...],
    figures: tuple[TabFigures, ...],
    sheets: tuple[str, ...],
    sources: HoursSources,
) -> RoleTab:
    """Describe « Heures »; ``tables``, ``figures``, ``sheets`` are in the order of the tabs."""
    groups: list[str] = []
    spans: list[range] = []
    first = 0
    for lot in estimate.lots:
        groups.append(f"{lot.number} {lot.label}".strip())
        spans.append(range(first, first + len(lot.tabs)))
        first += len(lot.tabs)
    groups.append(sources.outside)
    spans.append(range(first, first + (1 if estimate.outside_lot is not None else 0)))
    blocks = tuple(
        CodeBlock(
            code,
            sources.categories.get(code, ""),
            tuple(
                list_entry(role.label, role.code)
                for role in estimate.roles
                if role.category == code
            ),
        )
        for code in role_codes(estimate.roles)
    )

    def formula(member: int, criterion: str) -> str:
        # « Inclus » of the row of the tab in « Devis » keeps the tab out of the hours.
        return (
            f'IF({sources.summary}!$C${sources.tab_rows[member] + 1}="Oui",'
            f"SUMIFS({tables[member]}[[Heures totales]],"
            f"{tables[member]}[[Rôle ou catégorie]],{criterion}),0)"
        )

    def value(member: int, entry: str) -> float:
        return figures[member].hours_of_entry(entry)

    return RoleTab(
        f"Heures de main-d’œuvre — {estimate.project}",
        "Par rôle, sous son code comptable, selon la case « Inclus » de « Devis ». Un filtre "
        "masque les rôles et les codes sans heures : le lever les montre tous. Ni lu à l’import. "
        "Les colonnes masquées au-delà de « Part » donnent les heures de chaque onglet.",
        "Code comptable ou rôle",
        tuple(groups),
        tuple(spans),
        sheets,
        blocks,
        formula,
        value,
    )


def hours_formats(fmt: dict[str, Format]) -> RoleFormats:
    """Give the formats of the tab, from those of the workbook."""
    return RoleFormats(
        fmt["title"],
        fmt["italic"],
        fmt["head"],
        fmt["left"],
        fmt["lot"],
        fmt["hours"],
        fmt["lot_hours"],
        fmt["hours_bold"],
        fmt["percent"],
        fmt["lot_percent"],
        fmt["percent_bold"],
    )
