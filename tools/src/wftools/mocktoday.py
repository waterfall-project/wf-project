# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The examples of the indicators of the witness today, engendered (EP-02/L24, #287).

The witness is read once, on its whole structure of a thousand tasks (EP-14/L45a) — the offer and
the reference at their marking, the current revision today, the actual costs
(``wftools.mockindicators``) — and each example is one of four kinds, as the frame of #287 wants:
a reading of the state of today (the indicators of the estimate, of the remaining to commit and of
the project, the evolution of the indices, the tracking of the milestones, the curves, the
workload); a reading of an earlier instant (the estimate the offer kept at its marking, the
indicators the reference kept, the rate update its creation proposed); or a counterfactual variant
declared as such (``*_missing_rates``, ``estimate_indicators_work_package_without_task``,
``remaining_indicators_over_budget``, ``cost_curve_amendment``,
``cost_curve_subproject_unbudgeted``, ``project_indicators_without_current_revision``, and the
curves of a subproject no line relates to, read on the core alone, ``alone``). The portfolio sums
the indicators of the project in memory (``project_today``), never read back from the file the
same command writes.
"""

from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from typing import TYPE_CHECKING, cast

from wftools import (
    mockcore,
    mockhistory,
    mockspending,
    mocktext,
    mockwitnessrisks,
    mockwrites,
)
from wftools.mockcurves import Era, cost_curve, earned_value_curves, workload
from wftools.mockids import universe
from wftools.mockindicators import (
    PROJECT,
    READ_ON,
    Cost,
    Point,
    Reading,
    actual_costs,
    estimate,
    index_history,
    latest_today,
    milestone_tracking,
    missing_rates,
    offer,
    project_indicators,
    rate_update,
    reference,
    remaining_indicators,
    today,
)
from wftools.mockstructure import described
from wftools.mockwitness import (
    AMENDMENT_MERGED,
    CORE,
    ELECTRICAL_ENGINEERING,
    GENERATED,
    OFFER_MARKED,
    ORDER_RECEIVED,
    PAYMENT_DELAY,
    RISKS_IDENTIFIED,
    STUDIES_LINE,
    STUDIES_STARTED,
    SUBPROJECT_CONTROL,
    SUBPROJECT_TESTS,
    TODAY,
    WORK_BREAKDOWN,
    WorkPackage,
    fixture,
)
from wftools.mockwitnesscosts import COSTS
from wftools.mockwitnessrisks import Review

if TYPE_CHECKING:
    from wftools.mockstructure import JsonObject, JsonValue

OTHER_AMENDMENT = Decimal("15000.00")
OTHER_AMENDMENT_ON = date(2026, 3, 10)
"""The counterfactual amendment of ``cost_curve_amendment``: the rework of the detailed studies,
15,000 more on their line of subcontracting, as if contracted on 10 March 2026, which it budgets at
its amount of 2026: its budget steps by 15,000, the 103,000 the offer fixed, of 2025 projected on
2026, giving way to 118,000, the disbursement of the offer the 101 projected onto 2026 and the
rework (WF-REV-0050, #1628, US-4060). Another amendment than the amendment 2 the
current revision bears, not merged (``mockamendment``, #791): it is named by no number."""

UNBORNE_LOT = WorkPackage(universe(718), "Lot 2")
"""The counterfactual lot of ``estimate_indicators_work_package_without_task``: a second lot of the
work breakdown, entered after « Lot 1 », without post, that no task bears — the witness has one lot
alone, borne by the summary « Poste de commande » (WF-PRJ-0020, WF-DEV-0060, #1142)."""

REWORK_WORSENED = Decimal("0.6")
"""The counterfactual review of ``remaining_indicators_over_budget``: the risk of rework of the
wiring, still identified, re-examined today at 60 % instead of the 40 % of its last review, its
severity unchanged. Its provision, which no subproject bears, follows (WF-RIS-0010): 750,000 instead
of 500,000, more than the margin of the whole outside the subprojects, which it overruns; the two
subprojects keep theirs, of more than 600,000 each, which no re-estimate of their few started lines
could consume (WF-RAE-0020)."""

WORKSHOP = universe(472)
"""The node of organisation the filtered workload retains: the cabling workshop, under the
electrical design office, which holds the cable fitter alone (``org_nodes``, ``resource_roles``)."""


@dataclass(frozen=True, slots=True)
class Witness:
    """The revisions of the witness read once, and its actual costs."""

    offer: Reading
    reference: Reading
    today: Reading
    costs: list[Cost]

    @property
    def eras(self) -> list[Era]:
        """Return the references in force: the offer from its designation, then the reference.

        The offer was designated reference at the order (WF-REV-0040); the amendment 1 produced
        the reference 101, which stepped the reference budget (WF-REV-0050).
        """
        return [Era(ORDER_RECEIVED.on, self.offer), Era(AMENDMENT_MERGED.on, self.reference)]

    def points(self) -> list[Point]:
        """Return the points of the evolution of the indices: each marking, then today."""
        names = {
            entry["revision_id"]: entry["version_name"] for entry in fixture("revisions")["items"]
        }
        return [
            Point(self.offer, self.offer, names[self.offer.revision]),
            Point(self.reference, self.reference, names[self.reference.revision]),
            Point(self.today, self.reference, None),
        ]


def witness() -> Witness:
    """Read the witness once, on its whole structure."""
    return Witness(offer(), reference(), today(), actual_costs())


def alone() -> Witness:
    """Read the core of the witness as if the structure bore nothing else: a declared variant.

    Its three revisions described from the core alone, and the lines of cost written by hand — the
    drawn tasks, which the invoices of ``mockcosts.drawn`` are those of, are not there.
    """
    return Witness(
        offer(CORE),
        reference(mockwitnessrisks.reference(CORE)),
        today(CORE),
        actual_costs(COSTS),
    )


def project_today(read_once: Witness | None = None) -> JsonObject:
    """Return the indicators of the project today, as the portfolio sums them, in memory."""
    found = read_once or witness()
    return project_indicators(found.today, found.reference, found.costs)


def estimate_today(read_once: Witness | None = None) -> JsonObject:
    """Return the indicators of the estimate today, as the volume reads them, in memory.

    The previous marked revision of the current one is the reference itself.
    """
    found = read_once or witness()
    return estimate(found.today, against=found.reference, previous=found.reference)


def rework_worsened() -> Reading:
    """Return the current revision today, had the risk of rework been re-examined at 60 %.

    The counterfactual of ``remaining_indicators_over_budget`` (``REWORK_WORSENED``): a review of
    the risk made today, its severity kept, and its line of provision at the provision it gives
    (WF-RIS-0010); nothing else changes.
    """
    risk = mockwitnessrisks.REWORK
    worse = Review(TODAY, REWORK_WORSENED, risk.last.severity)
    provision = mockhistory.provision(replace(risk, reviews=(*risk.reviews, worse)))
    return today(
        mockwrites.amended(
            described(),
            line=mockwrites.on_line(cast("int", risk.provision_line), unit=provision),
        )
    )


def values() -> dict[str, JsonValue]:
    """Return the values of the examples of the indicators, by name."""
    found, core = witness(), alone()
    now, base, costs = found.today, found.reference, found.costs
    missing = frozenset({ELECTRICAL_ENGINEERING})
    worsened = rework_worsened()
    amended = reference(
        mockwrites.amended(
            mockcore.REFERENCE,
            line=lambda line: (
                # Designated by the amendment, the line is budgeted at its amount (WF-REV-0050).
                replace(line, unit=cast("Decimal", line.unit) + OTHER_AMENDMENT, budgeted=None)
                if line.number == STUDIES_LINE
                else line
            ),
        )
    )
    points = found.points()
    return {
        "estimate_indicators": estimate_today(found),
        "estimate_indicators_breakdown": estimate(found.offer),
        "estimate_indicators_missing_rates": estimate(
            now, against=base, previous=base, missing=missing
        ),
        "estimate_indicators_work_package_without_task": estimate(
            now, against=base, previous=base, breakdown=(*WORK_BREAKDOWN, UNBORNE_LOT)
        ),
        "missing_rates": missing_rates(now, now.lines, missing),
        "rate_update": rate_update(),
        "remaining_indicators": remaining_indicators(now, base, base, costs),
        "remaining_indicators_over_budget": remaining_indicators(worsened, base, base, costs),
        "project_indicators": project_today(found),
        "project_indicators_marked": project_indicators(base, base, costs),
        "project_indicators_subproject": project_indicators(now, base, costs, SUBPROJECT_CONTROL),
        "project_indicators_without_current_revision": project_indicators(
            latest_today(base), base, costs
        ),
        "index_history": index_history(points, costs),
        "index_history_subproject": index_history(points, costs, SUBPROJECT_CONTROL),
        "index_history_without_current_revision": index_history(
            [*points[:-1], Point(latest_today(base), base, None)], costs
        ),
        "milestone_tracking": milestone_tracking(points[:-1], points[-1]),
        "cost_curve": cost_curve(now, found.eras, costs),
        "cost_curve_payment_delays": cost_curve(now, found.eras, costs, delays=True),
        "cost_curve_amendment": cost_curve(
            now, [*found.eras, Era(OTHER_AMENDMENT_ON, amended)], costs
        ),
        "cost_curve_subproject": cost_curve(now, found.eras, costs, scope=SUBPROJECT_CONTROL),
        "cost_curve_subproject_empty": cost_curve(
            core.today, core.eras, core.costs, scope=SUBPROJECT_TESTS
        ),
        "cost_curve_subproject_unbudgeted": cost_curve(
            now, found.eras[:1], costs, scope=SUBPROJECT_CONTROL
        ),
        "cost_curve_subproject_empty_payment_delays": cost_curve(
            core.today, core.eras, core.costs, delays=True, scope=SUBPROJECT_TESTS
        ),
        "earned_value_curves": earned_value_curves(now, base, costs),
        "workload": workload(now, "current_remaining"),
        "workload_reference_budget": workload(base, "reference_budget"),
        "workload_marked_remaining": workload(base, "marked_remaining"),
        "workload_org_node": workload(now, "current_remaining", WORKSHOP),
        **mockspending.values(now, base),
    }


# --- What the summaries say ---------------------------------------------------------------------

_day, _count = mocktext.day, mocktext.count
_TODAY = _day(READ_ON)
_ZONES = {"nominal": "nominal", "watch": "vigilance", "alert": "alerte"}


def _obj(value: JsonValue) -> JsonObject:
    return cast("JsonObject", value)


def _get(found: dict[str, JsonValue], name: str) -> JsonObject:
    """Return the value of an example of the indicators that is an object."""
    return _obj(found[name])


def _objs(value: JsonValue) -> list[JsonObject]:
    return cast("list[JsonObject]", value)


def _money(value: JsonValue) -> str:
    """Write an amount the contract carries as French does."""
    return mocktext.amount(Decimal(cast("str", value)))


def _of(envelope: JsonValue) -> str:
    """Write an amount under its envelope as French does."""
    return _money(_obj(envelope)["value"])


def _on(value: JsonValue) -> str:
    """Write a day the contract carries as French does."""
    return _day(date.fromisoformat(cast("str", value)))


def _labels(parts: JsonValue, *, computed: bool) -> list[str]:
    """Return the labels of the parts of an estimate whose amount is computed, or is not."""
    return [
        cast("str", part.get("label") or "l'ensemble hors sous-projet").lower()
        for part in _objs(parts)
        if _obj(part["amount"])["is_computable"] is computed
    ]


def _series(curve: JsonObject, name: str) -> list[JsonObject]:
    """Return the points of a series of a curve."""
    return _objs(next(each for each in _objs(curve["series"]) if each["name"] == name)["points"])


def _estimate_summaries(found: dict[str, JsonValue]) -> dict[str, str]:
    now, missing = (
        _get(found, "estimate_indicators"),
        _get(found, "estimate_indicators_missing_rates"),
    )
    offered = _get(found, "estimate_indicators_breakdown")
    [lot] = _objs(now["by_work_package"])
    borne, unborne = _objs(
        _get(found, "estimate_indicators_work_package_without_task")["by_work_package"]
    )
    coverage = _obj(_get(found, "remaining_indicators")["coverage"])
    natures = ", ".join(
        f"{_of(part['amount'])} de {cast('str', part['label']).lower()}"
        for part in _objs(now["by_cost_type"])
    )
    touched = [
        *_labels(missing["by_cost_type"], computed=False),
        *_labels(missing["by_subproject"], computed=False),
        *_labels(missing["by_work_package"], computed=False),
    ]
    untouched = [
        *_labels(missing["by_cost_type"], computed=True),
        *_labels(missing["by_subproject"], computed=True),
    ]
    variant = (
        "si l'ingénierie électrique, la catégorie de ses lignes de câblage, n'avait pas de taux "
        "horaire pour 2026, l'année de référence de sa révision"
    )
    rates = ", ".join(
        f"{cast('str', rate['label']).lower()} de {_money(rate['previous_amount'])} à "
        f"{_money(rate['proposed_amount'])}"
        for rate in _objs(_get(found, "rate_update")["categories"])
    )
    return {
        "estimate_indicators": (
            f"Les indicateurs du devis de la révision courante au {_TODAY} : {_of(now['total'])} "
            f"au total, dont {natures} — la provision du risque encore identifié —, ventilés par "
            f"nature, par sous-projet et par le lot « {lot['label']} » du lotissement, que "
            f"porte la récapitulative « Poste de commande », {_of(lot['amount'])}. L'écart avec la "
            f"référence, {_of(now['delta_to_reference'])}, est aussi celui avec la révision "
            f"marquée précédente, la référence elle-même : les "
            f"{_money(coverage['remaining_provisions'])} de provision et les "
            f"{_money(coverage['occurred_cost'])} de coût à la survenance des risques "
            f"survenus, face aux {_money(coverage['reserve'])} de provisions qu'elle portait "
            f"(WF-DEV-0060, WF-RIS-0050)."
        ),
        "estimate_indicators_breakdown": (
            f"Les indicateurs du devis de l'offre v1.0, tels que son marquage du "
            f"{_day(OFFER_MARKED.on)} les a calculés et conservés, pendant le chiffrage "
            f"(WF-DAT-0040) : {_of(offered['total'])} au total, "
            f"aux taux de 2025, sans provision — aucun risque n'était identifié —, par nature en "
            f"montant et en part du total, dont la somme vaut cent pour cent ; tout dans "
            f"l'ensemble hors sous-projet, aucun n'étant encore déclaré (WF-PRJ-0050) ; le lot "
            f"du lotissement que porte la récapitulative « Poste de commande ». Ni révision de "
            f"référence ni révision marquée avant elle : aucun écart (WF-DEV-0060)."
        ),
        "estimate_indicators_missing_rates": (
            f"Le devis de la révision courante au {_TODAY} {variant} : le total, les écarts et ce "
            f"que touchent ses lignes — {', '.join(touched)} — ne se calculent pas, et nomment la "
            f"catégorie et l'année qui manquent ; {', '.join(untouched)} se calculent, mais leur "
            f"part du total non ; le calcul est refusé plutôt que fait avec un taux à zéro "
            f"(WF-DEV-0010, WF-DEV-0060)."
        ),
        "estimate_indicators_work_package_without_task": (
            f"Le devis de la révision courante au {_TODAY} si le lotissement avait, après le lot "
            f"« {borne['label']} », un second lot, « {unborne['label']} », sans poste et "
            f"qu'aucune tâche ne porte : ses montants sont ceux du devis du jour, le lot "
            f"« {borne['label']} » à {_of(borne['amount'])}, que porte la récapitulative « Poste "
            f"de commande » ; le lot « {unborne['label']} » est présenté sans total, son montant "
            f"et sa part non calculables plutôt que nuls (WF-DEV-0060)."
        ),
        "missing_rates": (
            f"Les taux horaires qui manqueraient au devis de la révision courante au {_TODAY} "
            f"{variant} : le calcul est refusé tant qu'elle n'en a pas (WF-DEV-0010)."
        ),
        "rate_update": (
            f"La mise à jour des taux présentée à la création de la révision 101, le "
            f"{_day(RISKS_IDENTIFIED.on)} — sa première saisie, l'identification des risques —, "
            f"dont l'année de référence est 2026 quand celle de l'offre copiée était 2025 : "
            f"créée par une saisie de risque, elle a appliqué les taux de l'offre projetés "
            f"jusqu'à 2026 ; catégorie par catégorie, chaque catégorie de main-d'œuvre de l'offre "
            f"à son taux de 2026 de la grille des taux, en regard du taux qu'elle conserve, celui "
            f"de 2025 corrigé d'une année d'inflation — {rates} —, que l'utilisateur accepte ou "
            f"refuse une à une (WF-REV-0060). La révision courante, ouverte la même année que la "
            f"référence qu'elle copie, n'en a aucune."
        ),
    }


def _scopes_said(answer: JsonObject) -> str:
    """Say the zone of each subproject from ``by_subproject``: those in alert by their overrun.

    A scope in alert is named with what it overruns its budget by; only the others are said
    nominal (WF-RAE-0020, WF-IHM-0070).
    """

    def name(entry: JsonObject) -> str:
        label = entry.get("label")
        return "l'ensemble hors sous-projet" if label is None else f"« {label} »"

    entries = _objs(answer["by_subproject"])
    alerts = [entry for entry in entries if entry["zone"] == "alert"]
    others = [entry for entry in entries if entry["zone"] != "alert"]
    said = [
        f"{name(entry)}, en alerte, dépasse son budget de {_money(entry['variance']).lstrip('-')}"
        for entry in alerts
    ]
    text = " ; ".join(said)
    if others:
        nominal = ", ".join(
            f"{name(entry)} {_ZONES[cast('str', entry['zone'])]}" for entry in others
        )
        text = f"{text} ; {nominal}" if alerts else nominal
    return text


def _margins(answer: JsonObject) -> str:
    """Say the margin on the reference budget and the deviation from the previous review.

    The margin is the budget less what is foreseen, the actual cost and the remaining to commit,
    as ``delta_to_reference`` carries it, in the sense of each subproject (#466); the deviation,
    the remaining to commit less that of the previous review.
    """
    return (
        f"la marge sur le budget de référence, {_money(answer['delta_to_reference'])} — le budget "
        f"moins le coût réel et le reste à engager, dans le sens des sous-projets — ; l'écart à "
        f"la revue précédente, {_money(answer['delta_to_previous_revision'])} — le reste à "
        f"engager courant moins celui de la référence à son marquage"
    )


def _remaining_summaries(found: dict[str, JsonValue]) -> dict[str, str]:
    left, over = (
        _get(found, "remaining_indicators"),
        _get(found, "remaining_indicators_over_budget"),
    )
    kept, worse = _obj(left["coverage"]), _obj(over["coverage"])
    rework = mockwitnessrisks.REWORK
    return {
        "remaining_indicators": (
            f"Le reste à engager de la révision courante au {_TODAY}, sur toute la structure de "
            f"mille tâches : {_money(left['total'])}, inflation comprise — les tâches non "
            f"démarrées à leur montant réestimé, calculé faute de réestimation depuis les "
            f"grandeurs de la référence, aux taux de 2026 que la révision conserve et sur leur "
            f"année de consommation courante, les tâches démarrées, le câblage des "
            f"armoires parmi elles, à leur montant réestimé, les tâches terminées — "
            f"les lignes fusionnées par la survenance du risque, budgétées à zéro, sont sur des "
            f"tâches terminées et comptent donc pour zéro — et "
            f"la provision du risque identifié (WF-RAE-0010). Par sous-projet, le coût réel et le "
            f"reste à engager face au budget : {_scopes_said(left)} ; {_margins(left)} ; la "
            f"couverture des risques (WF-RAE-0020, WF-RIS-0050)."
        ),
        "remaining_indicators_over_budget": (
            f"Variante contrefactuelle : le reste à engager de la révision courante au {_TODAY} "
            f"si le risque de reprise du câblage, encore identifié, était réexaminé aujourd'hui à "
            f"{REWORK_WORSENED * 100:.0f} % au lieu de {rework.last.probability * 100:.0f} %, sa "
            f"gravité inchangée : sa provision, qu'aucun sous-projet ne porte, passe de "
            f"{_money(kept['remaining_provisions'])} à {_money(worse['remaining_provisions'])} "
            f"(WF-RIS-0010), et le reste à engager à {_money(over['total'])} ; "
            f"{_scopes_said(over)} ; {_margins(over)} ; l'écart de couverture des risques, "
            f"{_money(worse['coverage_variance'])} (WF-RAE-0020, WF-IHM-0070, WF-RIS-0050)."
        ),
    }


def _indices(scope: JsonObject) -> str:
    """Say the indices of a scope today, and their zones."""
    point = _objs(scope["points"])[-1]
    cost, schedule = _obj(point["cost_index"]), _obj(point["schedule_index"])
    name = scope["label"] or ("le projet" if scope["scope"] == PROJECT else "hors sous-projet")
    if not _obj(cost["value"])["is_computable"]:
        return f"{name}, sans coût réel ni valeur planifiée, non calculables"
    return (
        f"{name}, indice de coût {cast('str', _obj(cost['value'])['value']).replace('.', ',')} "
        f"({_ZONES[cast('str', cost['zone'])]}), indice de délai "
        f"{cast('str', _obj(schedule['value'])['value']).replace('.', ',')} "
        f"({_ZONES[cast('str', schedule['zone'])]})"
    )


def _completed_drawn(reading: Reading) -> int:
    """Count the tasks drawn about the core that are completed at the day of a reading."""
    return sum(
        1
        for row in reading.rows
        if row.kind == mockcore.TASK
        and row.number >= GENERATED
        and reading.facet(row)["progress"] == "completed"
        and not reading.facet(row)["is_summary"]
    )


def _project_summaries(found: dict[str, JsonValue], read_once: Witness) -> dict[str, str]:
    project, marked = _get(found, "project_indicators"), _get(found, "project_indicators_marked")
    latest = _get(found, "project_indicators_without_current_revision")
    studies, acceptance = _objs(_get(found, "milestone_tracking")["milestones"])
    completed = _count(_completed_drawn(read_once.today))
    history = _get(found, "index_history")
    indices = " ; ".join(_indices(scope) for scope in _objs(history["scopes"]))
    latest_history = _get(found, "index_history_without_current_revision")
    latest_indices = " ; ".join(_indices(scope) for scope in _objs(latest_history["scopes"]))
    [control] = _objs(_get(found, "index_history_subproject")["scopes"])
    scoped = _get(found, "project_indicators_subproject")
    thresholds = _obj(history["thresholds"])
    marked_names = ", ".join(
        f"« {point['version_name']} »"
        for point in _objs(_objs(history["scopes"])[0]["points"])
        if point["version_name"] is not None
    )
    return {
        "project_indicators": (
            f"Les indicateurs du projet en cours au {_TODAY}, sur sa révision courante, toute la "
            f"structure de mille tâches sommée : le budget de référence de "
            f"{_money(project['reference_budget'])}, hors provisions ; la valeur planifiée de "
            f"{_money(project['planned_value'])} sur les dates de la référence ; la valeur acquise "
            f"de {_money(project['earned_value'])}, celle des études de détail et des {completed} "
            f"tâches tirées autour du cœur terminées, les tâches de la survenance n'en acquérant "
            f"pas ; le coût réel de {_money(project['actual_cost'])}, les pièces du périmètre "
            f"suivi, les factures de ces tâches comprises ; le reste à engager de "
            f"{_money(project['remaining'])}, provisions comprises ; d'où les avancements, les "
            f"deux indices et leur zone, leurs écarts et les trois projections à terminaison "
            f"(WF-IND-0010 à WF-IND-0080)."
        ),
        "project_indicators_marked": (
            f"Les indicateurs du projet sur sa révision « Référence », tels que son marquage du "
            f"{_day(AMENDMENT_MERGED.on)} les a calculés et conservés : rien n'était encore "
            f"planifié ni dépensé — les études de détail commencent le "
            f"{_day(STUDIES_STARTED.on)} —, donc ni indice de coût ni indice de délai, faute de "
            f"coût réel et de valeur planifiée ; le budget de référence de "
            f"{_money(marked['reference_budget'])} et le reste à engager de "
            f"{_money(marked['remaining'])}, qui compte les provisions des risques identifiés "
            f"(WF-IND-0010, WF-DAT-0040, WF-RAE-0010)."
        ),
        "project_indicators_without_current_revision": (
            f"Variante contrefactuelle : les indicateurs du projet au {_TODAY} s'il n'avait pas de "
            f"révision en cours — la révision 102 abandonnée ce matin, ses saisies défaites, les "
            f"terminaisons comprises —, calculés à la demande sur sa dernière révision marquée, "
            f"« Référence », avec le coût réel du jour, {_money(latest['actual_cost'])}, et non "
            f"conservés : la valeur planifiée de {_money(latest['planned_value'])} sur les dates "
            f"de la référence ; aucune valeur acquise, aucune tâche n'y étant terminée, d'où un "
            f"indice de coût nul et une projection au rythme constaté non calculable ; le reste à "
            f"engager de {_money(latest['remaining'])} qu'elle porte. Ses indicateurs conservés à "
            f"son marquage du {_day(AMENDMENT_MERGED.on)} ne changent pas : ce sont ceux de "
            f"project_indicators_marked (WF-IND-0010, WF-DAT-0040)."
        ),
        "project_indicators_subproject": (
            f"Les indicateurs du seul sous-projet « {control['label']} » (scope) au {_TODAY}, sur "
            f"la révision courante, que le contexte nomme : les mêmes grandeurs que celles du "
            f"projet, sommées sur ses seules lignes — le budget de référence de "
            f"{_money(scoped['reference_budget'])}, la valeur acquise de "
            f"{_money(scoped['earned_value'])}, le coût réel de {_money(scoped['actual_cost'])}, "
            f"le reste à engager de "
            f"{_money(scoped['remaining'])} —, d'où ses avancements, ses indices, leurs écarts et "
            f"ses projections (WF-IND-0020, WF-IND-0010 à WF-IND-0080)."
        ),
        "index_history": (
            f"L'évolution des indices du projet et de ses mailles : un point par révision "
            f"marquée à partir de l'état En cours — {marked_names}, sans indice calculable, rien "
            f"n'étant dépensé ni planifié à son marquage ; l'offre, marquée pendant le chiffrage, "
            f"n'a conservé que son devis (WF-DAT-0040, #468) — et le dernier au {_TODAY} pour la "
            f"révision en cours : {indices} ; les seuils du référentiel, "
            f"{_value(thresholds['cost_watch'])} et {_value(thresholds['cost_alert'])} "
            f"(WF-IND-0130, WF-REF-0170)."
        ),
        "index_history_without_current_revision": (
            f"Variante contrefactuelle : l'évolution des indices du projet au {_TODAY} s'il "
            f"n'avait pas de révision en cours — la révision 102 abandonnée ce matin, comme "
            f"project_indicators_without_current_revision la suppose — : le même point par "
            f"révision marquée à partir de l'état En cours, {marked_names}, et le dernier au "
            f"{_TODAY}, calculé à la demande sur la dernière révision marquée, « Référence », "
            f"avec le coût réel du jour : {latest_indices} ; ce dernier point porte la révision "
            f"du point qui le précède et aucun nom de version, que l'écran nomme « Au jour "
            f"courant » et non « Révision en cours » (WF-IND-0010, WF-IND-0130 ; US-4130)."
        ),
        "index_history_subproject": (
            f"L'évolution des indices du seul sous-projet « {control['label']} » (scope) : les "
            f"mêmes révisions que celle du projet, une maille au lieu de toutes, que le contexte "
            f"nomme ; {_count(len(_objs(control['points'])))} points, le dernier au {_TODAY} pour "
            f"la révision en cours : {_indices(control)} (WF-IND-0020, WF-IND-0130)."
        ),
        "milestone_tracking": (
            f"Le diagramme temps/temps du projet au {_TODAY} : un point marking par révision "
            f"marquée à l'état En cours — la référence ; l'offre, marquée pendant le chiffrage, "
            f"n'en donne aucun, ni le jour courant, ni la révision en cours, qui ne donne que la "
            f"liste des jalons et leur terminaison. La réception des études, prévue au "
            f"{_on(studies['completed_on'])} par la référence, terminée ce jour-là : son point "
            f"completion sur la diagonale, et aucun après ; la réception usine, ajoutée par "
            f"l'avenant 1, prévue au {_on(_objs(acceptance['points'])[0]['forecast_date'])} par "
            f"la référence et non terminée : ce seul point, et elle ne traverse pas la diagonale "
            f"(WF-IND-0090 ; US-4690, #6349)."
        ),
    }


def _curve_summaries(found: dict[str, JsonValue], read_once: Witness) -> dict[str, str]:
    curve, amended = _get(found, "cost_curve"), _get(found, "cost_curve_amendment")
    project = _get(found, "project_indicators")
    earned_points = _series(_get(found, "earned_value_curves"), "earned_value")
    completed = _count(_completed_drawn(read_once.today))
    budget = _series(curve, "reference_budget")
    projection = _series(curve, "project_manager_projection")
    [step] = _objs(curve["steps"])
    second = _objs(amended["steps"])[1]
    (after,) = (
        point["amount"]
        for point in _series(amended, "reference_budget")
        if point["date"] == second["date"]
    )
    cash = _objs(_get(found, "cost_curve_payment_delays")["cash_out_by_month"])
    to_come = sum((Decimal(cast("str", month["forecast"])) for month in cash), Decimal(0))
    planned_end = _series(_get(found, "earned_value_curves"), "planned_value")[-1]
    studied = next(point for point in earned_points if Decimal(cast("str", point["amount"])) > 0)
    control = _get(found, "cost_curve_subproject")
    [control_step] = _objs(control["steps"])
    control_budget = _series(control, "reference_budget")
    control_projection = _series(control, "project_manager_projection")
    control_spent = _series(control, "actual_cost")[-1]
    # The month the budget of the subproject starts to grow: after the last point at nought.
    amounts = [Decimal(cast("str", point["amount"])) for point in control_budget]
    if not amounts or amounts[0] != 0 or amounts[-1] == 0:
        message = "the budget of the control station should start at nought and grow"
        raise ValueError(message)
    rest = next(at for at, amount in enumerate(amounts) if amount > 0)
    rising = date.fromisoformat(cast("str", control_budget[rest - 1]["date"])) + timedelta(days=1)
    labels = {entry["subproject_id"]: entry["label"] for entry in fixture("subprojects")}
    unbudgeted = _get(found, "cost_curve_subproject_unbudgeted")
    indices = _objs(_get(found, "earned_value_curves")["indices"])
    costed = next(
        point
        for point in reversed(indices)
        if not _obj(_obj(point["cost_index"])["value"])["is_computable"]
    )
    last: JsonObject = {"scope": PROJECT, "label": None, "points": [indices[-1]]}
    return {
        "cost_curve": (
            f"La courbe de coûts cumulés du projet au {_TODAY}, au pas du mois, chaque point "
            f"portant le cumul à la fin du mois : le budget de référence cumulé sur les dates de "
            f"la référence, qui atteint ses {_money(budget[-1]['amount'])} à la fin du mois où "
            f"elle finit, le {_on(budget[-1]['date'])} ; la marche de l'avenant 1, fusionné le "
            f"{_day(AMENDMENT_MERGED.on)}, au point de son mois, le {_on(step['date'])}, où "
            f"le budget de l'offre désignée référence cède la place à celui de la révision "
            f"« Référence » : l'écart des cumulés des deux références à cette date, "
            f"{_money(step['amount'])} — ni l'une ni l'autre ne prévoyait encore de dépenser, "
            f"et une marche nulle reste une marche (WF-IND-0100-A) — ; le coût "
            f"réel par date de pièce, mois par mois, et à la date de calcul, un point de plus, "
            f"{_money(project['actual_cost'])} ; la projection du chef de projet, qui en part et "
            f"étale le reste à engager sur les dates de la révision courante jusqu'au "
            f"{_on(projection[-1]['date'])}, {_money(projection[-1]['amount'])} (WF-IND-0100)."
        ),
        "cost_curve_payment_delays": (
            f"La même courbe décalée des délais de paiement — {PAYMENT_DELAY} jours sur les "
            f"débours, l'ingénierie de détail, les borniers, le matériel et la sous-traitance des "
            f"tâches tirées, aucun sur la main-d'œuvre — : ce sont "
            f"les décaissements. Le budget de référence et la projection sont décalés ligne par "
            f"ligne, la provision du risque identifié ajoutée à la fin de la tâche qui la porte ; "
            f"le coût réel ne l'est pas. Les décaissements passés, par mois de date de pièce, et "
            f"ceux à venir, dont la somme, {mocktext.amount(to_come)}, égale le reste à engager "
            f"(WF-IND-0100)."
        ),
        "cost_curve_amendment": (
            f"La même courbe si un autre avenant que l'avenant 2 « reprise des essais », que la "
            f"révision courante porte sans l'avoir fusionné — la reprise des études de détail, "
            f"{mocktext.amount(OTHER_AMENDMENT)} de plus sur leur ligne de sous-traitance, que "
            f"l'avenant budgète à son montant — avait été contractualisé le "
            f"{_day(OTHER_AMENDMENT_ON)} : une seconde marche, au point de son mois, le "
            f"{_on(second['date'])}, de {_money(second['amount'])}, l'écart des cumulés des deux "
            f"références à cette date — ce que la nouvelle prévoyait de plus à la fin du mois —, "
            f"le budget de référence y valant {_money(after)}, puis cumulé sur la nouvelle "
            f"référence, jusqu'à {_money(_series(amended, 'reference_budget')[-1]['amount'])} ; "
            f"les études étant terminées, le reste à engager et la projection ne changent pas "
            f"(WF-IND-0100)."
        ),
        "cost_curve_subproject": (
            f"La courbe de coûts cumulés du seul sous-projet « {labels[SUBPROJECT_CONTROL]} » au "
            f"{_TODAY} (scope), que le contexte nomme : la marche de l'avenant 1, au point de son "
            f"mois, le {_on(control_step['date'])}, {_money(control_step['amount'])} — l'écart "
            f"des cumulés du sous-projet à cette date, l'offre n'en déclarant aucun et la "
            f"référence n'y prévoyant encore rien — ; puis le budget de "
            f"référence de ses seules lignes, cumulé au pas du mois sur les dates de la référence, "
            f"qui croît à partir de {_month(rising.strftime('%Y-%m'))}, jusqu'à "
            f"{_money(control_budget[-1]['amount'])} le "
            f"{_on(control_budget[-1]['date'])} ; le coût réel de ses seules pièces, "
            f"{_money(control_spent['amount'])} ; la projection du chef de projet, qui étale son "
            f"reste à engager jusqu'à {_money(control_projection[-1]['amount'])} (WF-IND-0020, "
            f"WF-IND-0100)."
        ),
        "cost_curve_subproject_empty": (
            f"Variante contrefactuelle : la courbe de coûts cumulés du seul sous-projet "
            f"« {labels[SUBPROJECT_TESTS]} » au {_TODAY} (scope) si la structure ne portait que "
            f"le cœur du témoin, dont aucune ligne de la référence ni de la révision en cours ne "
            f"relève de lui, et aucune ligne de coût réel ne lui est imputée — ses trois séries "
            f"sans point et aucune marche ; rien à tracer, que l'écran dit (WF-IND-0020, "
            f"WF-IND-0100). Dans la structure de mille tâches, les lots « Ligne d'essais » en "
            f"relèvent, et leurs tâches terminées lui imputent leurs factures."
        ),
        "cost_curve_subproject_unbudgeted": (
            f"Variante contrefactuelle : la courbe du seul sous-projet "
            f"« {labels[SUBPROJECT_CONTROL]} » au {_TODAY} (scope) si l'avenant 1 n'avait pas été "
            f"contractualisé, l'offre restant la référence, la révision en cours et les pièces "
            f"inchangées. L'offre ne déclarait aucun sous-projet : le budget de référence est sans "
            f"point, et aucune marche ; le coût réel de ses pièces, "
            f"{_money(_series(unbudgeted, 'actual_cost')[-1]['amount'])}, et la projection du chef "
            f"de projet, jusqu'à "
            f"{_money(_series(unbudgeted, 'project_manager_projection')[-1]['amount'])}, restent "
            f"tracés — une série sans point n'est que celle qui n'a rien à tracer (WF-IND-0020, "
            f"WF-IND-0100)."
        ),
        "cost_curve_subproject_empty_payment_delays": (
            f"La même variante du sous-projet « {labels[SUBPROJECT_TESTS]} », le cœur lu seul, "
            f"demandée avec les délais de paiement (payment_delays) : ses trois séries sans "
            f"point, aucune marche, et aucun mois de décaissement — rien n'est payé ni à payer "
            f"pour lui (WF-IND-0020, WF-IND-0100)."
        ),
        "earned_value_curves": (
            f"Les courbes de valeur acquise du projet au {_TODAY}, sur toute la structure, au pas "
            f"du mois, chaque point portant le cumul à la fin du mois : la valeur planifiée, sur "
            f"les dates de la référence, qui atteint le budget de référence à la fin du mois où "
            f"elle finit, le {_on(planned_end['date'])} ; la valeur acquise, par marches au point "
            f"du mois de la terminaison de chaque tâche — les études de détail au "
            f"{_on(studied['date'])}, puis les {completed} tâches tirées terminées —, "
            f"{_money(project['earned_value'])} à la date de calcul, un point de plus ; le coût "
            f"réel par date de pièce, mois par mois jusqu'à la date de calcul, "
            f"{_money(project['actual_cost'])} (WF-IND-0110). À chaque point de la valeur "
            f"acquise, l'indice de coût et l'indice de délai lus sur ces cumulés (indices), non "
            f"calculables tant que le coût réel ou la valeur planifiée cumulés sont nuls, jamais "
            f"zéro — l'indice de coût jusqu'au {_on(costed['date'])} —, le dernier, à la date de "
            f"calcul, celui de la carte : {_indices(last)} (WF-IND-0130 ; #6350)."
        ),
    }


def _month(value: JsonValue) -> str:
    """Write a month of the contract as French does: juin 2026."""
    year, month = cast("str", value).split("-")
    return _day(date(int(year), int(month), 1)).removeprefix("1er ")


def _value(value: JsonValue) -> str:
    """Write a decimal of the contract as French does: 0,9."""
    return cast("str", value).replace(".", ",")


def _the(label: JsonValue) -> str:
    """Name a role with its article, elided before a vowel: l'ingénieur, le technicien."""
    named = cast("str", label).lower()
    return f"l'{named}" if named[0] in "aeéèiouh" else f"le {named}"


def _loads(plan: JsonObject) -> str:
    """Say the load of each role of a workload: its hours, its months, or its capacity alone."""
    said: list[str] = []
    for role in _objs(plan["roles"]):
        months = _objs(role["months"])
        label = _the(role["label"])
        if not months:
            said.append(f"{label}, sans charge, avec sa capacité seule")
            continue
        hours = sum((Decimal(cast("str", month["hours"])) for month in months), Decimal(0))
        said.append(
            f"{label}, {mocktext.amount(hours)} h de {_month(months[0]['month'])} à "
            f"{_month(months[-1]['month'])}, en regard de sa capacité de "
            f"{mocktext.amount(Decimal(cast('str', role['capacity_monthly_hours'])))} h par mois"
        )
    return " ; ".join(said)


def _totals(plan: JsonObject) -> str:
    """Say the totals of the months of a workload: their span, the least and the greatest."""
    totals = _objs(plan["monthly_totals"])
    hours = [Decimal(cast("str", month["hours"])) for month in totals]
    return (
        f"le total de chaque mois, de {_month(totals[0]['month'])} à "
        f"{_month(totals[-1]['month'])} sans trou, de {mocktext.amount(min(hours))} à "
        f"{mocktext.amount(max(hours))} h, que le sommet de la barre porte (monthly_totals, #1247)"
    )


def _detail(plan: JsonObject) -> str:
    """Say the detail of a workload by task: the tasks of each role, and its months (#3096)."""
    roles = _objs(plan["roles"])
    counts = ", ".join(
        f"{_count(len(_objs(role['tasks'])))} pour {_the(role['label'])}"
        for role in roles
        if role["tasks"]
    )
    fewest = min(roles, key=lambda role: len(_objs(role["months"])))
    return (
        f"chaque rôle détaille ses tâches dans l'ordre de leur début, puis du planning — "
        f"{counts} —, chacune avec son début, sa fin, ses heures et leurs parts par mois, dont la "
        f"somme est la charge du rôle (WF-DEV-0090) ; un rôle comme une tâche ne porte que les "
        f"mois où il est chargé, {_the(fewest['label'])} {_count(len(_objs(fewest['months'])))} "
        f"sur les {_count(len(_objs(plan['monthly_totals'])))} du plan (#3096)"
    )


def _workload_summaries(found: dict[str, JsonValue]) -> dict[str, str]:
    now, filtered = _get(found, "workload"), _get(found, "workload_org_node")
    kept = {cast("str", role["resource_role_id"]) for role in _objs(filtered["roles"])}
    others = [
        _the(role["label"]) for role in _objs(now["roles"]) if role["resource_role_id"] not in kept
    ]
    left_out = " et ".join(others) + (
        ", d'un autre nœud, n'y figure pas"
        if len(others) == 1
        else ", d'autres nœuds, n'y figurent pas"
    )
    reference = _loads(_get(found, "workload_reference_budget"))
    return {
        "workload": (
            f"Le plan de charge du projet sur le reste à engager de la révision en cours, au "
            f"{_TODAY} : par rôle et par mois, les heures des lignes de main-d'œuvre des tâches "
            f"non terminées, chacune étalée sur les heures ouvrées de sa tâche après la date de "
            f"calcul — aucun mois passé — : {_loads(now)} ; {_totals(now)} ; et {_detail(now)} "
            f"(WF-DEV-0070)."
        ),
        "workload_reference_budget": (
            f"Le même plan de charge sur les montants budgétés de la révision de référence, chaque "
            f"ligne étalée sur toute la durée de sa tâche : {reference} ; et "
            f"{_totals(_get(found, 'workload_reference_budget'))} (WF-DEV-0070)."
        ),
        "workload_marked_remaining": (
            f"Le même plan de charge sur les montants réestimés de la révision marquée "
            f"« Référence », nommée par revision_id, à son marquage, aucune tâche n'étant "
            f"terminée : {_loads(_get(found, 'workload_marked_remaining'))} (WF-DEV-0070)."
        ),
        "workload_org_node": (
            f"Le même plan de charge sur le reste à engager de la révision en cours, restreint au "
            f"nœud « {filtered['org_node_label']} » (`org_node_id`) et à ses descendants : "
            f"{_loads(filtered)} ; {left_out} ; le plan nomme le "
            f"nœud retenu, que l'en-tête affiche sans lire l'arbre d'organisation (WF-DEV-0070, "
            f"WF-REF-0070, WF-ARC-0020)."
        ),
    }


def examples() -> dict[str, JsonObject]:
    """Return the named examples of the indicators of the witness, by file name."""
    found, read_once = values(), witness()
    summaries = {
        **_estimate_summaries(found),
        **_remaining_summaries(found),
        **_project_summaries(found, read_once),
        **_curve_summaries(found, read_once),
        **_workload_summaries(found),
        **mockspending.summaries(found),
    }
    return {
        f"{name}.json": mocktext.example(summaries[name], value) for name, value in found.items()
    }
