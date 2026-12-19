# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The examples of the contract that were awaited, posed with its version 1.6.0 (US-4460/L1).

Five examples the author asked for, each one in an issue of the contract (`docs/api/DECISIONS.md`,
« Les exemples qui manquaient »), derived from the readings they vary, never copied:

- ``portfolio_projects_period_inverted.json``, ``getPortfolioProjects``: the list of §4.6.2 read
  today on a period of the scope whose end precedes its start, filtered by a range of the
  reference budget that holds: the period is refused, the filter is not named (WF-PTF-0010,
  WF-IHM-0130; #4164);
- ``portfolio_workload_completed.json`` and ``pilot_health_completed.json``,
  ``getPortfolioWorkload`` and ``getPortfolioPilotHealth``: the two views read with the completed
  projects retained, which change nothing in them (WF-PTF-0060, WF-PTF-0110; G-05, #1714);
- ``import_planning_calendar_gap_refused.json``, ``getImport``: the synthetic planning in calendar
  gap (``import_planning_calendar_gap``), its application refused, which no longer offers the
  choice of its duration rule (WF-ARC-0100; #4904);
- ``task_import_apply_failed.json``, ``getBackgroundTask``: the application of the estimate of the
  amendment 2 (``task_import_succeeded``) failed on a fault of the service, nothing written
  (WF-INTF-0080, WF-ARC-0090; #4904).

Nothing here reads the clock or draws at random, nor a file the same command writes.
"""

from datetime import date
from typing import TYPE_CHECKING, cast

from wftools import mocktext
from wftools.mockcorrelations import correlation
from wftools.mockexchanges import import_commands
from wftools.mockportfolio import REFUSED_BOUNDS, portfolio, risky_projects
from wftools.mockportfoliotime import DAY, pilot_health, portfolio_workload, scope
from wftools.mockwitness import fixture

if TYPE_CHECKING:
    from wftools.mockstructure import JsonObject

PERIOD_INVERTED = "portfolio_projects_period_inverted"
APPLY_FAILED = "task_import_apply_failed"
"""The names of the examples that carry an error, from which their correlation is derived."""

PERIOD_END = "2026-01-01"
"""The end of the period of the scope asked inverted, before its start; the shared example of every
view, written by hand (``portfolio_period_inverted``), is the one source of the start (`period`),
and says both days in its summary."""


def period() -> tuple[str, str]:
    """Return the period asked inverted: its start, read from the shared example, and its end."""
    refused = cast("JsonObject", fixture("portfolio_period_inverted"))
    fields = cast("list[JsonObject]", refused["fields"])
    return cast("str", cast("JsonObject", fields[0]["params"])["minimum"]), PERIOD_END


WORKLOAD_STATES = ["in_progress", "pricing", "completed"]
HEALTH_STATES = ["in_progress", "completed"]
"""The states the two views retain once the completed projects are asked besides theirs."""

APPLY_FAILED_AT = ("2026-06-03T14:07:10Z", 60)
"""When the application that fails ended, and how far it had gone."""


def period_inverted() -> JsonObject:
    """Return the 422 of the list read on a period of the scope inverted, a filter that holds.

    The end of the period is named, ``params.minimum`` the start given (README of the contract, « A
    period… »); the range of the reference budget, its lower bound first, is not named.
    """
    return {
        "code": "VALIDATION_FAILED",
        "status": 422,
        "fields": [
            {
                "pointer": "/query/to",
                "code": "VALUE_OUT_OF_RANGE",
                "params": {"minimum": period()[0]},
            }
        ],
        "correlation_id": correlation(PERIOD_INVERTED),
    }


def with_states(view: JsonObject, states: list[str], rows: list[JsonObject]) -> JsonObject:
    """Return a view of the portfolio read with other states retained: only its scope says so.

    A completed project counts for nothing in the workload and the health (G-05): the view is the
    same, and its scope names the states asked.
    """
    told = cast("JsonObject", view["scope"])
    asked = scope(rows, states, cast("str | None", told["org_node_id"]))
    return {**view, "scope": asked}


def calendar_gap_refused() -> JsonObject:
    """Return the planning in calendar gap, its application refused (counterfactual).

    Confirmed by an account whose permission to enter the planning was withdrawn since the
    analysis: the file deleted, the import ``refused``, no longer applicable, its expiry gone; its
    report and the task of its analysis stay (WF-ARC-0100; I-01, #1789).
    """
    analysed = fixture("import_planning_calendar_gap")
    status = "refused"
    return analysed | {
        "status": status,
        "expires_at": None,
        "available_commands": import_commands(status, cast("JsonObject", analysed["report"])),
    }


def apply_failed() -> JsonObject:
    """Return the application of the estimate of the amendment 2, failed on a fault of the service.

    Nothing is written (WF-INTF-0080): the problem is an internal error, with its correlation.
    """
    finished_at, progress = APPLY_FAILED_AT
    return fixture("task_import_succeeded") | {
        "status": "failed",
        "progress": progress,
        "finished_at": finished_at,
        "problem": {
            "code": "INTERNAL_ERROR",
            "status": 500,
            "correlation_id": correlation(APPLY_FAILED),
        },
    }


def examples() -> dict[str, JsonObject]:
    """Return the awaited examples, by file name."""
    rows = cast("list[JsonObject]", portfolio()["items"])
    risky = risky_projects(rows)
    low, high = REFUSED_BOUNDS
    today = mocktext.day(DAY)
    first, last = (mocktext.day(date.fromisoformat(bound)) for bound in period())
    gap = fixture("import_planning_calendar_gap")
    applied = fixture("task_import_succeeded")
    return {
        f"{PERIOD_INVERTED}.json": mocktext.example(
            f"La liste du portefeuille du §4.6.2 lue au {today} (as_of) sur la période du "
            f"{first} au {last} (from, to), filtrée de "
            f"{mocktext.amount(low)} à {mocktext.amount(high)} de budget de référence : la fin "
            f"de la période du périmètre précède son début, et to est refusé, désigné par "
            f"/query/to, le début nommé — la règle de toute période du contrat ; les bornes du "
            f"budget, justes, ne sont pas nommées, et aucune liste vide ne tient lieu de refus "
            f"(WF-PTF-0010, WF-IHM-0130, #4164).",
            period_inverted(),
        ),
        "portfolio_workload_completed.json": mocktext.example(
            f"Le plan de charge agrégé du portefeuille au {today} (portfolio_workload), les "
            f"projets terminés retenus en plus des projets en cours et des offres en chiffrage : "
            f"un projet terminé n'a plus rien à engager, et ne charge aucun rôle ; la vue est la "
            f"même, et seul son périmètre nomme l'état demandé (WF-PTF-0060, WF-PTF-0010 ; G-05, "
            f"#1714).",
            with_states(portfolio_workload(rows), WORKLOAD_STATES, rows),
        ),
        "pilot_health_completed.json": mocktext.example(
            f"La santé du pilotage au {today} (pilot_health), les projets terminés retenus en "
            f"plus des projets en cours : un projet terminé n'a plus de revue à tenir, et ne lève "
            f"aucun signal ; la vue est la même, et seul son périmètre nomme l'état demandé "
            f"(WF-PTF-0110, WF-PTF-0010 ; G-05, #1714).",
            with_states(pilot_health(rows, risky), HEALTH_STATES, rows),
        ),
        "import_planning_calendar_gap_refused.json": mocktext.example(
            f"Variante contrefactuelle : l'import de « {gap['filename']} » en écart de calendrier "
            f"(import_planning_calendar_gap), confirmé par un compte dont la permission de saisir "
            f"le planning a été retirée depuis l'analyse ; l'application refusée, son fichier est "
            f"supprimé et l'import se lit refusé (refused), sans échéance : il ne s'applique "
            f"plus, la condition manquante nommée à sa commande apply, et la règle des durées ne "
            f"se choisit plus ; son compte rendu, son écart de calendrier compris, et la tâche de "
            f"son analyse demeurent (WF-ARC-0100, WF-IHM-0090, #4904).",
            calendar_gap_refused(),
        ),
        f"{APPLY_FAILED}.json": mocktext.example(
            f"L'autre issue de l'application de l'import du devis de l'avenant 2 « reprise des "
            f"essais » (task_import_succeeded, {applied['task_id']}) : sa tâche échouée à "
            f"{mocktext.hour(APPLY_FAILED_AT[0])}, à {APPLY_FAILED_AT[1]} %, sur une défaillance "
            f"du service ; rien n'est écrit, et l'import se lit échoué (failed). Une variante "
            f"contrefactuelle : l'application du témoin aboutit (WF-INTF-0080, WF-ARC-0090, "
            f"WF-IHM-0080, #4904).",
            apply_failed(),
        ),
    }
