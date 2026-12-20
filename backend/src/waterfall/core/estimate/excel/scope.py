# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The mention of scope of an estimate exported filtered to what a differential designates.

Pure, as the writer and the reader it serves (US-4950/L1). « Présentation » carries it under the
format and its version, in A3 and B3: « Périmètre » and the differential it names — a row that a
whole workbook leaves empty, the format keeping its name and its version (WF-INTF-0110, annex B).
The import recognises the file by A3 before any analysis (WF-INTF-0100). Below the identity of the
project, the presentation counts what the differential removes, which the file does not carry,
and gives its net amount (US-4940), so that the total of the lines present is not taken for it.
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from decimal import Decimal

    from waterfall.core.estimate.excel.model import Estimate, Scope

# The label of A3, which the import reads: a whole workbook leaves the row empty.
SCOPE_LABEL = "Périmètre"
REMOVED_TASKS = "Tâches retirées"
REMOVED_LINES = "Lignes retirées"
AMOUNT = "Montant de l’avenant, inflation comprise"
NO_AMOUNT = "non calculable"
STATE = "État de l’avenant"
TO_UPDATE = "à actualiser : exporté contre sa base"
CONTENT = "Contenu"
NOTHING = "l’avenant ne change rien : aucune tâche ni aucune ligne"


def mention(scope: Scope) -> str:
    """Give the mention of scope of a filtered export, which names the differential."""
    return f"Ce que change l’avenant « {scope.differential} »"


def changes_nothing(estimate: Estimate) -> bool:
    """Tell a filtered estimate that carries no task and whose differential removes nothing."""
    scope = estimate.scope
    tabs = [tab for lot in estimate.lots for tab in lot.tabs]
    if estimate.outside_lot is not None:
        tabs.append(estimate.outside_lot)
    return (
        scope is not None
        and not any(tab.tasks for tab in tabs)
        and scope.removed_tasks == 0
        and scope.removed_lines == 0
    )


def scope_rows(estimate: Estimate) -> list[tuple[str, str | int | Decimal]]:
    """Give the rows « Présentation » adds for a filtered export, none for a whole one.

    What the differential removes, its net amount — a number, or « non calculable » without a
    base —, its state when it is to update, and a file without any line said so.
    """
    scope = estimate.scope
    if scope is None:
        return []
    rows: list[tuple[str, str | int | Decimal]] = [
        (REMOVED_TASKS, scope.removed_tasks),
        (REMOVED_LINES, scope.removed_lines),
        (AMOUNT, NO_AMOUNT if scope.amount is None else scope.amount),
    ]
    if not scope.up_to_date:
        rows.append((STATE, TO_UPDATE))
    if changes_nothing(estimate):
        rows.append((CONTENT, NOTHING))
    return rows
