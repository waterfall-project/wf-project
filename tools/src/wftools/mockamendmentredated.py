# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The duration of a task entered on the amendment 2, and the tasks it re-dates, marked (#6985).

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

from datetime import date
from typing import TYPE_CHECKING, Any, cast

from wftools import mockamendment, mocktext
from wftools.mockamendmentwrites import amendment_write
from wftools.mockgestures import tasks_said
from wftools.mockwitness import N
from wftools.mockwrites import amended, on_task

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
