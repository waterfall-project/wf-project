# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The date entered on a milestone in manual mode, and the two dates refused (US-5340, #7095).

« La date de début ou de fin saisie sur un jalon en mode manuel déplace le jalon entier à cette
date, au début de la journée travaillée, et il reste un jalon ; un début et une fin différents
saisis ensemble pour un jalon sont refusés, et rien n'est écrit » (WF-PLA-0020). The end of a lot,
a milestone drawn about the core, put in manual mode with its date in one write, as the date of a
delivery the customer imposes: the answer is the difference of two readings of the structure
(``wftools.mockwrites``), as every gesture of ``wftools.mockgestures``, never written by hand. The
refusal names the milestone by its node and its label.

Beside ``mockgestures``, which these examples would carry past the limit of a source file.
"""

from datetime import date
from typing import TYPE_CHECKING, Any, cast

from wftools import mockdating, mocktext, mockwitness
from wftools.mockcorrelations import correlation
from wftools.mockgestures import network_task
from wftools.mockstructure import described
from wftools.mockwrites import amended, on_task, totals_said, volume_write

if TYPE_CHECKING:
    from wftools.mockstructure import JsonObject
    from wftools.mockwitness import Task

type Node = dict[str, Any]

DATED = "Fin du lot 3.2"
"""The milestone dated: no other write renders it (#421)."""

ENTERED = date(2027, 5, 24)
"""The date entered on DATED: the Monday after the Friday its predecessors finish on."""

OTHER = date(2027, 5, 28)
"""The finish sent with the start ENTERED for DATED: the Friday of the same week."""

REFUSED = "task_milestone_dates_refused"


def milestone() -> Task:
    """Return the milestone the date is entered on, as the structure describes it."""
    return network_task(DATED)


def computed() -> date:
    """Return the day the links of the milestone place it at, before the date entered."""
    return mockdating.schedule(described())[milestone().number].start.day


def task_milestone_dated() -> JsonObject:
    """Return what updateTaskFacet answers to the manual mode and the start of the milestone.

    The mode and the start alone are sent, without hours: both its ends are at the start of that
    day, and its duration stays nought.
    """
    number = milestone().number
    entered = on_task(number, manual=(ENTERED, ENTERED), at_day_start=True)
    return volume_write(amended(described(), entered), [number])


def task_milestone_dates_refused() -> JsonObject:
    """Return what updateTaskFacet answers to a start and a finish that differ for the milestone."""
    task = milestone()
    return {
        "code": "VALIDATION_FAILED",
        "status": 422,
        "fields": [
            {
                "pointer": "/finish/date",
                "code": "MILESTONE_SINGLE_DATE",
                "params": {"node_id": mockwitness.node_id(task.number), "label": task.label},
            }
        ],
        "correlation_id": correlation(REFUSED),
    }


def examples() -> dict[str, JsonObject]:
    """Return the named examples of the date of a milestone in manual mode, by file name."""
    dated = task_milestone_dated()
    moved = len(cast("list[Node]", dated["rescheduled"]))
    return {
        "task_milestone_dated.json": mocktext.example(
            f"Le jalon « {DATED} », tiré autour du cœur, passé en mode manuel en une écriture, son "
            f"seul début saisi sans heure au {mocktext.day(ENTERED)}, quand le calcul le plaçait "
            f"le {mocktext.day(computed())} : le jalon entier se place au début de cette journée "
            f"travaillée, son début et sa fin au même instant, sa durée reste nulle et il reste un "
            f"jalon ; une version de plus. Ses successeurs liés fin à début commencent le même "
            f"jour ; {mocktext.count(moved)} tâches sont replanifiées sans être écrites "
            f"(rescheduled), par leurs dates ou par leur marge ; avec lui, "
            f"ses récapitulatives et {totals_said(dated)} (WF-PLA-0020, WF-PLA-0050, #7095).",
            dated,
        ),
        f"{REFUSED}.json": mocktext.example(
            f"Un début le {mocktext.day(ENTERED)} et une fin le {mocktext.day(OTHER)} envoyés "
            f"ensemble pour le jalon « {DATED} », en mode manuel : un jalon n'a qu'une date ; "
            f"refusés sur la date de fin, le jalon nommé par son nœud et son libellé ; rien n'est "
            f"écrit (WF-PLA-0020, #7095).",
            task_milestone_dates_refused(),
        ),
    }
