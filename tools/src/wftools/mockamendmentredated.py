# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The duration of a task entered on the amendment 2, and the tasks it re-dates, marked (#6985).

And the hours entered on a line the amendment already modifies, which stays marked (US-4920).

On a branch, each task a write re-dates without returning it whole (`NodesWritten.rescheduled`)
carries its mark, judged as the read of the branch judges it, and the dates of its base alone
(`NodeSchedule.difference`, `NodeSchedule.base`, US-4920). The rework of the trials of the wiring,
which the amendment adds after the mounting, lengthened from five days to eight: the commissioning,
which follows it, finishes later than in the main structure — `modified`, the dates of the main
structure in regard —, and the mounting, before it, sees its float alone change — `modified` by its
amounts, which the amendment lowers, its dates those of the main structure: its base names no date.

The answer is the difference of two readings of the differential, before and after the gesture
(``mockamendmentwrites.amendment_write``), never written by hand.
"""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any, cast

from wftools import mockamendment, mocktext
from wftools.mockamendmentwrites import (
    AMENDMENT_BLOCK,
    ENTERED_LINE,
    amendment_write,
    block_pasted,
    entered_roots,
)
from wftools.mockgestures import tasks_said
from wftools.mockwitness import Line, N
from wftools.mockwrites import amended, on_task, totals_said

if TYPE_CHECKING:
    from wftools.mockstructure import JsonObject

type Node = dict[str, Any]

RESUMED_DAYS = 8
"""The duration entered on the rework of the trials, five days on the amendment as described."""


def task_duration_entered_amendment() -> JsonObject:
    """Return what updateTaskFacet answers to the duration of the rework of the trials, eight days.

    The task written is the one the amendment adds; its successor, the commissioning, and the
    mounting before it are re-dated, each with its mark and the dates of its base (#6985).
    """
    roots = amended(mockamendment.amendment(), task=on_task(N.TESTS_RESUMED, days=RESUMED_DAYS))
    return amendment_write(roots, [N.TESTS_RESUMED])


HOURS_LINE = N.COMMISSIONING_LINE
HOURS_ENTERED = Decimal(130)
"""The line of the commissioning, that the amendment already modifies — 120 hours instead of the 80
of the main structure — and the hours entered on it: a hundred and thirty (US-4920)."""


def estimate_line_hours_amendment() -> JsonObject:
    """Return what updateEstimateLine answers to the hours of a line the amendment modifies.

    The line stays `modified`, the base of the main structure in regard: the mark of its row and
    the values of its base do not change with an entry on another cell of the row (US-4920). The
    block pasted on the amendment (``paste_applied_amendment``) already wrote the line, one version
    further: the entry follows the paste, and leaves the structure one version further still
    (#421).
    """
    pasted, targets = block_pasted(AMENDMENT_BLOCK, ENTERED_LINE, entered_roots())

    def entered(each: Line) -> Line:
        return replace(each, hours=HOURS_ENTERED) if each.number == HOURS_LINE else each

    answer = amendment_write(
        amended(pasted, line=entered), [HOURS_LINE], following=(pasted, targets)
    )
    version = cast("int", answer["structure_lock_version"])
    return {**answer, "structure_lock_version": version + 1}


def _hours_example() -> JsonObject:
    """Return the example of the hours entered on a line the amendment already modifies."""
    entered = estimate_line_hours_amendment()
    amendment = mockamendment.structure("amendment")
    on = (
        f"Sur l'« {amendment['label']} », différentiel non fusionné de la révision courante, dont "
        f"le devis se saisit quel que soit l'état du projet (WF-DEV-0050)"
    )
    [line] = cast("list[Node]", entered["nodes"])
    facet = cast("Node", line["estimate_line"])
    base = cast("Node", cast("Node", line["base"])["estimate_line"])
    before = cast("Node", {row.number: row for row in mockamendment.rows()}[HOURS_LINE].node)
    return mocktext.example(
        f"{on}, les heures de la ligne « {facet['label']} », que l'avenant modifie déjà, saisies "
        f"à {facet['hours']} au lieu de {cast('Node', before['estimate_line'])['hours']}, après "
        f"le collage du bloc de la ligne saisie plus haut (paste_applied_amendment), qui l'a "
        f"écrite d'abord : une version de plus que lui. La ligne reste modifiée (difference), "
        f"et sa base, celle de la structure principale, reste celle de la lecture "
        f"({base['hours']} h) ; son montant suit les heures. Avec elle, ses ancêtres, "
        f"{tasks_said(entered, 'ancestors')}, {totals_said(entered)}, et le compteur du "
        f"différentiel passé à {entered['structure_lock_version']} (WF-RIS-0030, WF-REV-0110, "
        f"US-4920).",
        entered,
    )


def _day(instant: object) -> str:
    return mocktext.day(date.fromisoformat(cast("Node", instant)["date"]))


def examples() -> dict[str, JsonObject]:
    """Return the named example of the duration entered on the amendment 2."""
    answer = task_duration_entered_amendment()
    labels = {row.number: row.label for row in mockamendment.rows()}
    own = {mockamendment.own_id(number): number for number in (N.COMMISSIONING, N.MOUNTING)}
    redated = {own[each["node_id"]]: each for each in cast("list[Node]", answer["rescheduled"])}
    pushed, mounting = redated[N.COMMISSIONING], redated[N.MOUNTING]
    base = cast("Node", pushed["base"])["task"]
    written = cast("list[Node]", answer["nodes"])[0]
    return {
        "estimate_line_hours_amendment.json": _hours_example(),
        "task_duration_entered_amendment.json": mocktext.example(
            f"Sur l'« {mockamendment.structure('amendment')['label']} », différentiel non "
            f"fusionné de la révision courante, la durée de la « {written['task']['label']} », "
            f"que l'avenant ajoute, saisie à {RESUMED_DAYS} jours au lieu de 5 : ajoutée, une "
            f"version de plus. Les tâches qu'elle redate sans les écrire (rescheduled) portent "
            f"leur marque, comme la lecture de la branche les marque, et les seules dates de leur "
            f"base qui diffèrent (#6985) : la « {labels[N.COMMISSIONING]} », qui la suit, finit le "
            f"{_day(pushed['finish'])} au lieu du {_day(base['finish'])}, sa fin et son début "
            f"de la structure principale en regard ; le « {labels[N.MOUNTING]} », avant elle, ne "
            f"change que de marge, modifié par ses montants, que l'avenant réduit : sa base ne "
            f"nomme aucune date ({mounting['difference']}, base vide). Avec elle, ses ancêtres, "
            f"{tasks_said(answer, 'ancestors')}, et le compteur du différentiel passé à "
            f"{answer['structure_lock_version']} (WF-REV-0110, WF-PLA-0020).",
            answer,
        ),
    }
