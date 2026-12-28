# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The story of the drone payload computer: two offers, the order, a review a month, the closure.

Dates are relative to the month the set is anchored at: the order 23 months before it, a review on
the first Monday of each month after the order, the closure two months before the anchor.
"""

from typing import TYPE_CHECKING

from wftools import demodrone
from wftools.demodronerisks import (
    COMPATIBILITY,
    DISCOVERED,
    INITIAL,
    INTERFACE_BOARD,
    OCCURRENCE,
    REVIEWS,
    Risk,
)
from wftools.demoplan import WEEK, Item, Line, Plan, links

if TYPE_CHECKING:
    from wftools.demojson import Writer

ORDER_MONTH = -23
REVIEW_COUNT = demodrone.MONTHS_OF_WORK
AMENDMENT_MONTH = 8
# The new lead time of the components of the prototypes, said at a review, in weeks: 14 first.
CONNECTORS = 19

OFFER_V1 = """Hypothèses de chiffrage : études neuves, trois prototypes et 25 équipements de série ;
taux de l'activité Défense et Aéronautique, inflation de 2 % par an ; coût des essais de
qualification estimé d'après un devis de laboratoire. Hypothèses de planification : 20 mois de la
commande à la recette, approvisionnements longs commandés dès la conception détaillée, série en
cinq lots après la PRR. La maintenance en conditions opérationnelles fait l'objet d'une tranche
optionnelle, non chiffrée et non levée."""
OFFER_V2 = """Optimisation budgétaire : la carte d'interfaces d'un équipement précédent est
réutilisée, adaptée au besoin, au lieu d'une carte nouvelle ; les tâches de spécification, de
schéma, de routage, de justification et de câblage correspondantes sont retirées. Le risque de mise
au point d'une carte nouvelle disparaît, un risque de compatibilité de la carte réutilisée
apparaît. Planning et autres hypothèses inchangés ; la tranche de maintenance en conditions
opérationnelles reste optionnelle et non chiffrée."""

# Month after the order -> what the review says.
NOTES = {
    1: "Lancement tenu, plans de management émis.",
    2: "Exigences en consolidation avec le client.",
    3: "L'analyse de menaces du client ouvre trois risques nouveaux.",
    4: "Préparation de la PDR ; les études préliminaires convergent.",
    5: "PDR prononcée ; les risques d'interfaces, de liaison et d'export sont écartés.",
    6: "Conception en cours ; le traitement d'images demandera une optimisation, planifiée.",
    7: "Instrumentation du banc livrée en avance de quatre semaines : la valeur acquise passe "
    "devant la valeur planifiée.",
    8: "Avenant d'enregistrement demandé ; tests logiciels resserrés pour tenir le planning.",
    9: "Pré-essais CEM ajoutés ; la carte réutilisée est compatible.",
    10: "Connecteurs durcis en retard : le fournisseur des composants porte son délai à 19 "
    "semaines. La livraison d'octobre manque à la valeur acquise et la TRR glisse de deux "
    "semaines ; substitution engagée.",
    11: "CDR prononcée. Le retard des connecteurs pèse encore sur les cartes prototypes.",
    12: "Câblage et intégration mécanique resserrés : la moitié du retard des connecteurs est "
    "rattrapée.",
    13: "Essais préliminaires resserrés : le retard des connecteurs est résorbé, la TRR avancée "
    "d'une semaine. Le fournisseur des boîtiers de série annonce sa recette en avance.",
    14: "Boîtiers de série recettés par le fournisseur six semaines en avance : la valeur "
    "acquise repasse devant la valeur planifiée.",
    15: "Aptitude aux essais prononcée ; la plupart des risques de conception sont écartés.",
    16: "Le laboratoire de qualification remet ses résultats avec une semaine de retard, absorbée "
    "par la marge : la QR n'est pas déplacée.",
    17: "Validation système ; couverture des risques sous 5 %.",
    18: "Qualification prononcée.",
    19: "Premier article conforme ; production des lots de série.",
    20: "Lots 3 à 5 en fabrication et recette.",
    21: "Recette prononcée ; clôture de l'affaire.",
}
# Month -> what was spent against what was estimated.
FACTORS = {4: "0.99", 8: "0.985", 12: "1.00", 13: "0.99"}
FACTOR = "0.97"


def _when(month: int, day: int | str = "first_monday", hour: int = 9) -> dict[str, object]:
    return {"month": month, "day": day, "hour": hour}


def _split(plan: Plan, key: str, extra: tuple[str, str, str, int, str]) -> None:
    """Make a task not started a summary: its own work, and work nobody had planned."""
    held = plan.items[key]
    suffix, label, role, hours, produced = extra
    plan.change(
        key,
        summary=True,
        lines=(),
        produces=(),
        after=(),
        scope="Récapitulatif des travaux prévus et non prévus",
    )
    plan.add(
        Item(
            f"{key}-base",
            f"{held.label} — travaux prévus",
            parent=key,
            scope=held.scope,
            produces=held.produces,
            after=held.after,
            days=held.days,
            lines=held.lines,
        )
    )
    plan.add(
        Item(
            f"{key}-{suffix}",
            label,
            parent=key,
            scope=f"travail non prévu : {label.lower()}",
            produces=(produced,),
            after=((f"{key}-base", 0),),
            days=2 * WEEK,
            lines=demodrone.labour(f"{role}:{hours}"),
        )
    )


def _lead_time(plan: Plan, key: str, weeks: int, said: str) -> None:
    """Change the lead time of a supplier: the link of the delivery, and the note of the order."""
    held = next(row for row in demodrone.PURCHASES if row[0] == key)
    promised = held[5]
    plan.change(f"liv-{key}", after=((f"cmd-{key}", weeks * WEEK),))
    plan.change(
        f"cmd-{key}",
        note=f"AR reçu le {{fin}} — délai {promised} semaines. {said} : "
        f"délai porté à {weeks} semaines.",
    )


def _early_bench(plan: Plan) -> None:
    _lead_time(plan, "moy", 8, "Livraison anticipée annoncée par le fournisseur")


def _late_connectors(plan: Plan) -> None:
    _lead_time(plan, "comp", CONNECTORS, "AR révisé, connecteurs durcis en retard")


def _recover_and_test(plan: Plan) -> None:
    plan.change("val-calc", days=10)
    plan.change("cab-calc", days=10)
    cem = ("cem", "Pré-essais CEM de la carte de calcul", "ING-CARTE", 40)
    _split(plan, "val-calc", (*cem, "Compte rendu des pré-essais CEM"))


def _slow_processing(plan: Plan) -> None:
    plan.change("dev-trt2", days=30)
    optimised = ("opt", "Optimisation du traitement d'images", "DEV", 80)
    _split(plan, "dev-trt2", (*optimised, "Traitement optimisé sur la cible"))


def _recover_software(plan: Plan) -> None:
    plan.change("tu", days=15)
    plan.change("int-log", days=10)


def _recover_prototype(plan: Plan) -> None:
    for key in ("cab-alim", "cab-itf", "int-meca", "int-hw"):
        if key in plan.items:
            plan.change(key, days=10)


def _recover_trials(plan: Plan) -> None:
    plan.change("essais-prel", days=10)
    plan.change("etat-conf", days=5)
    # The supplier of the housings, ahead of its time, delivers before its date.
    plan.change("st-m-rec", after=links("st-m-cdr+25"))


def _late_laboratory(plan: Plan) -> None:
    plan.change("st-q-rec", after=links("suivi-cem+10 suivi-clim+10 suivi-vib+10"))


# Month after the order -> what changes in the plan at its review.
GLIDES = {
    6: _slow_processing,
    7: _early_bench,
    8: _recover_software,
    9: _recover_and_test,
    10: _late_connectors,
    12: _recover_prototype,
    13: _recover_trials,
    16: _late_laboratory,
}


ESTIMATES = {
    5: (("boit-conc", "l1", 150, "Étanchéité plus complexe que prévu"),),
    7: (("dev-acq2", "l1", 125, "Pilotes à reprendre"),),
    15: (("val-fonc", "l1", 170, "Scénarios de mission ajoutés"),),
}


def _amend(plan: Plan) -> None:
    plan.add(Item("av", "Avenant n°1 — enregistrement embarqué", summary=True))
    for key, label, role, hours, produced, after in (
        (
            "av-spec",
            "Spécification de l'enregistreur",
            "ING-EXI",
            60,
            "Spécification de l'enregistrement",
            "cdr",
        ),
        (
            "av-dev",
            "Développement de l'enregistreur",
            "DEV",
            140,
            "Composant d'enregistrement",
            "av-spec",
        ),
        (
            "av-val",
            "Validation de l'enregistreur",
            "ING-IVV",
            70,
            "Rapport de validation de l'enregistreur",
            "av-dev int-hw",
        ),
    ):
        plan.add(
            Item(
                key,
                label,
                parent="av",
                scope="enregistrement des séquences à bord",
                produces=(produced,),
                after=links(after),
                lines=demodrone.labour(f"{role}:{hours}"),
            )
        )
    plan.change("mconf-fin", after=links("rap-ess rap-qual av-val"))


def _risk_line(risk: Risk, budget: float, writer: Writer) -> dict[str, object]:
    role = risk.role
    hours = round(risk.share * budget / writer.rate(role))
    return writer.line(
        Line(
            "l1",
            demodrone.ROLE_LABELS[role],
            role=role,
            hours=hours,
            subproject=demodrone.ROLE_SUBPROJECT[role],
        )
    )


def _declare(risk: Risk, budget: float, writer: Writer, probability: str) -> dict[str, object]:
    return {
        "op": "declare",
        "key": risk.key,
        "label": risk.label,
        "description": risk.description,
        "mitigation": risk.mitigation,
        "probability": probability,
        "provision_task": "recette",
        "subproject": demodrone.ROLE_SUBPROJECT[risk.role],
        "tasks": [
            {
                "key": f"r-{risk.key}",
                "label": risk.work,
                "duration": "20d",
                "links": [{"after": risk.after, "lag": "0d"}],
                "description": f"Périmètre : {risk.work.lower()}.",
                "lines": [_risk_line(risk, budget, writer)],
            }
        ],
    }


def project(writer: Writer) -> dict[str, object]:
    """Give the project as its file describes it."""
    first = demodrone.offer_plan()
    budget = writer.budget(first)
    second = first.copy()
    demodrone.reuse_the_board(second)

    risks = [_declare(each, budget, writer, each.probability) for each in INITIAL]
    risks.append(_declare(INTERFACE_BOARD, budget, writer, INTERFACE_BOARD.probability))
    events: list[dict[str, object]] = [
        {
            "type": "offer",
            "at": _when(ORDER_MONTH - 2),
            "name": "Offre v1",
            "description": OFFER_V1.replace("\n", " "),
            "changes": [writer.add(first, key) for key in first.items],
            "risks": risks,
        },
        {
            "type": "offer",
            "at": _when(ORDER_MONTH - 1),
            "name": "Offre v2",
            "description": OFFER_V2.replace("\n", " "),
            "changes": writer.changes(first, second),
            "risks": [
                {
                    "op": "review",
                    "key": INTERFACE_BOARD.key,
                    "probability": "0",
                    "state": "dismissed",
                },
                _declare(COMPATIBILITY, budget, writer, COMPATIBILITY.probability),
            ],
        },
        {"type": "order", "at": _when(ORDER_MONTH, 10)},
    ]
    plan = second
    for month in range(1, REVIEW_COUNT + 1):
        events.append(_review(plan, month, budget, writer))
        if month == AMENDMENT_MONTH:
            amended = plan.copy()
            _amend(amended)
            events.append(
                {
                    "type": "amendment",
                    "at": _when(ORDER_MONTH + month, 20),
                    "label": "Avenant n°1",
                    "name": "Avenant n°1",
                    "description": "Le client demande l'enregistrement embarqué des séquences : "
                    "spécification, développement et validation ajoutés, sans déplacer la recette.",
                    "changes": writer.changes(plan, amended),
                }
            )
            plan = amended
    events.append(
        {
            "type": "exit",
            "at": _when(ORDER_MONTH + REVIEW_COUNT, 24),
            "state": "completed",
            "reason": "Recette prononcée, toutes les tâches achevées, affaire close sous son "
            "budget.",
        }
    )
    return _file(events)


def _reviewed(key: str, probability: str) -> dict[str, object]:
    state = "identified" if probability != "0" else "dismissed"
    return {"op": "review", "key": key, "probability": probability, "state": state}


def _review(plan: Plan, month: int, budget: float, writer: Writer) -> dict[str, object]:
    before = plan.copy()
    if month in GLIDES:
        GLIDES[month](plan)
    changes = writer.changes(before, plan)
    changes += [
        {"op": "estimate", "task": task, "line": line, "hours": hours, "reason": reason}
        for task, line, hours, reason in ESTIMATES.get(month, ())
    ]
    risks: list[dict[str, object]] = [
        _declare(each, budget, writer, each.probability) for each in DISCOVERED.get(month, ())
    ]
    if month == OCCURRENCE[0]:
        risks.append(dict[str, object](op="occur", key=OCCURRENCE[1]))
    risks += [_reviewed(key, probability) for key, probability in REVIEWS.get(month, ())]
    return {
        "type": "review",
        "at": _when(ORDER_MONTH + month),
        "name": "Revue de {mois}",
        "description": NOTES[month],
        "cost_factor": FACTORS.get(month, FACTOR),
        "changes": changes,
        "risks": risks,
    }


def _file(events: list[dict[str, object]]) -> dict[str, object]:
    return {
        "key": "drone",
        "seed": 2417,
        "project": {
            "label": "Calculateur de charge utile pour drone tactique",
            "client": "Vellay Systèmes Aériens",
            "description": "Étude, qualification et fourniture de 25 calculateurs de charge "
            "utile pour un drone tactique : 4 mois d'offre, 20 mois de réalisation. La "
            "maintenance en conditions opérationnelles fait l'objet d'une tranche optionnelle, "
            "ni chiffrée ni levée.",
            "activity": "DA",
            "code": "DA.2417",
            "code_at": "order",
            "inflation_rate": "0.02",
            "win_probability": "0.7",
        },
        "created": _when(ORDER_MONTH - 4, 15),
        "planning_start": _when(ORDER_MONTH, 12),
        "contributors": [
            {"email": "claire.besson@acme.example", "kind": "project_manager"},
            {"email": "mathieu.lacroix@acme.example", "kind": "project_manager"},
            {"email": "isabelle.fontaine@acme.example", "kind": "contributor"},
            {"email": "helene.marchand@acme.example", "kind": "contributor"},
            {"email": "karim.benali@acme.example", "kind": "contributor"},
            {"email": "philippe.renaud@acme.example", "kind": "contributor"},
            {"email": "visiteur@acme.example", "kind": "contributor"},
        ],
        "subprojects": [{"key": key, "label": label} for key, label in demodrone.SUBPROJECTS],
        "work_packages": [
            {
                "key": key,
                "label": label,
                "order_items": [
                    {"key": item, "label": name, "deliverables": list(held)}
                    for item, package, name, held in demodrone.ORDER_ITEMS
                    if package == key
                ]
                or [{"key": f"{key}-poste", "label": label}],
            }
            for key, label in demodrone.PACKAGES
        ],
        "timelines": [{"key": "jalons", "label": "Jalons du cycle"}],
        "events": events,
    }
