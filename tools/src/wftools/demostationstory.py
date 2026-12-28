# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The story of the communication station: three offers, the order, a review a month, a draft.

Dates are relative to the month the set is anchored at: the order 19 months before it, a review on
the first Monday of each month since, the last one at the anchor. The radio frequency
subcontractor slips, and the CDR with it; the plan is recovered, the first article passed, the
series engaged. The mean time between failures measured at the qualification is lower than
predicted, and the support is priced again.
"""

from typing import TYPE_CHECKING

from wftools import demodrone, demostation
from wftools.demoplan import WEEK, Line, links
from wftools.demostationrisks import (
    DEPENDENCE,
    DISCOVERED,
    IN_HOUSE,
    INITIAL,
    OCCURRENCES,
    PARALLEL,
    REVIEWS,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from wftools.demodronerisks import Risk
    from wftools.demojson import Writer
    from wftools.demoplan import Plan

ORDER_MONTH = -19
REVIEW_COUNT = 19
AMENDMENT_MONTH = 6
# The review that follows the measure of the mean time between failures.
MTBF_MONTH = 15
CODE = "DA.2511"
CLIENT = "Ormeval Véhicules Spéciaux"

_PREDICTED = demostation.support(demostation.MTBF_PREDICTED)
_MEASURED = demostation.support(demostation.MTBF_MEASURED)
_FAILURES_PREDICTED = f"{_PREDICTED.failures:.1f}".replace(".", ",")
_FAILURES_MEASURED = f"{_MEASURED.failures:.1f}".replace(".", ",")

DESCRIPTION = (
    "Étude, qualification et production de 40 postes durcis de liaison de données, embarqués sur "
    "véhicule, pour un intégrateur de véhicules : 6 mois d'offre, 24 mois de réalisation. "
    "Tranche ferme jusqu'au premier de série avec un lot initial de rechanges ; tranche "
    "optionnelle de production en série des 40 équipements et tranche optionnelle de maintien "
    "en conditions opérationnelles au forfait annuel, affermies ensemble par avenant. La "
    "conception de la radiofréquence et des antennes est sous-traitée. Paramètres du soutien : "
    f"{_PREDICTED.figures()}. Le MTBF est prévisionnel, à remesurer en qualification."
)

OFFER_V1 = (
    "Première offre. Hypothèses de chiffrage : toutes les études faites en interne, antennes et "
    "radiofréquence comprises, avec leurs moyens de mesure ; taux de l'activité Défense et "
    "Aéronautique, inflation de 2 % par an ; essais de qualification d'après un devis de "
    "laboratoire. Hypothèses de planification : 24 mois de la commande à la fin de la série, "
    "premier article après la qualification. Les tranches optionnelles (série et soutien) sont "
    "chiffrées à part et ne figurent pas dans la structure."
)
OFFER_V2 = (
    "Optimisation budgétaire : la conception de la radiofréquence et des antennes, qu'Acme ne "
    "maîtrise pas, est sous-traitée à Hertzia Études au lieu d'un développement interne. Les "
    "tâches internes, leurs moyens de mesure et le risque de mise au point des antennes sont "
    "retirés ; la sous-traitance d'études (480 000 €) et ses jalons entrent, avec un risque de "
    "dépendance au sous-traitant. Planning et autres hypothèses inchangés."
)
OFFER_V3 = (
    "Optimisation de délai : la qualification est menée en parallèle du premier de série, qui "
    "ne l'attend plus et démarre après la TRR. La liaison entre la QR et le premier article est "
    "remplacée ; la couverture des risques monte d'un risque de reprise du premier article. "
    "Coût des travaux inchangé."
)

# Month after the order -> what the review says.
NOTES = {
    1: "Lancement tenu. L'analyse du besoin est bouclée avec une semaine d'avance grâce aux "
    "ateliers tenus avec le client.",
    2: "SRR prononcée. La rédaction de la STB s'est terminée en avance. L'analyse de menaces du "
    "client ouvre deux risques : cybersécurité et bilan de masse.",
    3: "Avance confirmée sur l'ingénierie système et les premières études ; l'environnement de "
    "développement sera prêt plus tôt. Consultation radiofréquence close.",
    4: "Hertzia Études retenue. Elle annonce un retard de sa PDR fournisseur (équipe incomplète) : "
    "la PDR Acme en dépend. Risque de retard du sous-traitant relevé à 50 %.",
    5: "La PDR fournisseur d'Hertzia glisse encore : la PDR Acme suit, et avec elle les 25 % du "
    "contrat radiofréquence, qui manquent à la valeur acquise.",
    6: "PDR prononcée, avec le retard d'Hertzia. Le modem FPGA est plus complexe que chiffré ; "
    "risques d'interfaces, d'export et de masse écartés. Le client annonce l'affermissement des "
    "tranches de série et de soutien.",
    7: "Avenant d'affermissement signé. Hertzia annonce que sa CDR fournisseur glissera : la "
    "chaîne radiofréquence n'est pas figée. La CDR Acme est menacée. Risques de série et de "
    "soutien ouverts.",
    8: "Le risque de retard du sous-traitant survient : la CDR fournisseur d'Hertzia est repoussée "
    "de huit semaines au total, et la CDR Acme de six. Appui d'Acme chez le sous-traitant ; le "
    "logiciel profite du délai et prend de l'avance.",
    9: "La CDR fournisseur d'Hertzia n'est pas là : la CDR Acme glisse avec elle. Le fournisseur "
    "des composants des prototypes allonge son délai de deux semaines.",
    10: "La CDR n'est pas tenue à sa date de référence. C'est la CDR fournisseur d'Hertzia, avec "
    "les 25 % du contrat qu'elle porte, qui creuse l'écart de valeur acquise, avec la CDR Acme.",
    11: "CDR fournisseur puis CDR Acme prononcées : la situation est "
    "stabilisée. Plan de rattrapage "
    "sur le câblage, les validations, l'intégration et la recette fournisseur.",
    12: "Recette fournisseur d'Hertzia tenue plus tôt que replanifié ; les cartes prototypes sont "
    "câblées et validées plus vite que prévu.",
    13: "Une anomalie d'intégration radiofréquence survient : campagne de correction engagée. "
    "Le logiciel 1.0 et la validation du FPGA avancent.",
    14: "TRR prononcée. Les kits électroniques de série, commandés à la CDR, arrivent avec la même "
    "glissade qu'elle : c'est le creux de la valeur acquise du mois.",
    15: (
        f"L'essai d'endurance mesure un MTBF de {_MEASURED.mtbf} heures au lieu de "
        f"{_PREDICTED.mtbf} : le soutien est réestimé. Pannes attendues : "
        f"{_FAILURES_MEASURED} par an au lieu de {_FAILURES_PREDICTED} ; réparation : "
        f"{_MEASURED.repair_hours} heures au lieu de {_PREDICTED.repair_hours} ; stock de "
        f"rechanges : {_MEASURED.stock} au lieu de {_PREDICTED.stock}. Kits de série reçus."
    ),
    16: "Essais de qualification tenus au laboratoire ; le premier article se "
    "prépare en parallèle.",
    17: "QR et PRR/FAI prononcées, en avance sur la référence. La production en série s'engage ; "
    "les kits du second appel sont reçus plus tôt, et le câblage est plus rapide que les gammes.",
    18: "Série engagée : le lot 1 est monté, en avance sur la référence.",
    19: "Équipements 1 à 20 livrés en avance. Seconde source de connecteurs à l'étude.",
}
# Month -> what was spent against what was estimated.
FACTORS = {5: "1.02", 6: "1.03", 7: "1.04", 8: "1.05", 9: "1.05", 10: "1.04", 11: "1.02"}
FACTOR = "0.99"


def _early(plan: Plan, *keys: str, days: int) -> None:
    for key in keys:
        plan.change(key, days=days)


def _advance_need(plan: Plan) -> None:
    _early(plan, "besoin", days=15)


def _advance_stb(plan: Plan) -> None:
    _early(plan, "stb-redac", days=8)


def _advance_forge(plan: Plan) -> None:
    _early(plan, "env-log", "arch-log0-part", days=8)


def _supplier_pdr(plan: Plan) -> None:
    plan.change("st-rf-pdr", after=links("st-rf-sig+47"))


def _supplier_pdr_again(plan: Plan) -> None:
    plan.change("st-rf-pdr", after=links("st-rf-sig+55"))


def _supplier_cdr(plan: Plan) -> None:
    plan.change("st-rf-cdr", after=links("st-rf-pdr+88"))


def _supplier_cdr_again(plan: Plan) -> None:
    plan.change("st-rf-cdr", after=links("st-rf-pdr+108"))
    _early(plan, "log-ihm", "log-sup", days=12)


def _late_components(plan: Plan) -> None:
    weeks = 14 + 2
    plan.change("liv-comp", after=(("cmd-comp", weeks * WEEK),))
    plan.change(
        "cmd-comp",
        note="AR reçu le {fin} — délai 14 semaines. AR révisé à la revue du mois : délai porté "
        f"à {weeks} semaines.",
    )


def _advance_software(plan: Plan) -> None:
    _early(plan, "dev-ihm-lot1", "dev-ihm-lot2", "dev-radio-lot1", "dev-radio-lot2", days=8)


def _recover(plan: Plan) -> None:
    _early(plan, "cab-calc", days=7)
    _early(plan, "cab-alim", "cab-itf", days=3)
    _early(plan, "val-calc-alim", "val-calc-mem", "val-calc-synth", days=3)
    _early(plan, "int-hw-chargement", "int-hw-liaisons", days=4)
    _early(plan, "int-hw-radio", "essais-prel", days=8)
    plan.change("st-rf-rec", after=links("st-rf-cdr+27"))


def _recover_more(plan: Plan) -> None:
    _early(plan, "int-log", days=11)
    _early(plan, "val-fpga", days=11)


def _recover_validation(plan: Plan) -> None:
    _early(plan, "val-fonc-banc", "val-fonc-veh", days=8)
    _early(plan, "val-ssi", "val-perf", days=12)


def _series_faster(plan: Plan) -> None:
    for lot in range(1, demostation.SERIES_LOTS + 1):
        _early(plan, f"lot{lot}-mont", days=8)


def _recover_all(plan: Plan) -> None:
    _recover(plan)
    _recover_more(plan)


def _supplier_cdr_again_and_software(plan: Plan) -> None:
    _supplier_cdr_again(plan)
    _advance_software(plan)


# Month after the order -> what changes in the plan at its review.
GLIDES: dict[int, Callable[[Plan], None]] = {
    1: _advance_need,
    2: _advance_stb,
    3: _advance_forge,
    4: _supplier_pdr,
    5: _supplier_pdr_again,
    7: _supplier_cdr,
    8: _supplier_cdr_again_and_software,
    9: _late_components,
    11: _recover_all,
    14: _recover_validation,
    17: _series_faster,
}
# Month after the order -> the lines reestimated: task, line, hours, why.
ESTIMATES: dict[int, tuple[tuple[str, str, int, str], ...]] = {
    6: (("fpga-conc-modem", "l1", 280, "Modem plus complexe que chiffré"),),
    12: (("int-hw-radio", "l1", 100, "Appui à l'intégration des antennes"),),
    15: (("val-fonc-veh", "l1", 120, "Essais en roulage supplémentaires"),),
}


def _support_again(plan: Plan) -> list[dict[str, object]]:
    """Price the support again from the mean time between failures measured."""
    found: list[dict[str, object]] = []
    steering, repair, parts = demostation.support_lines(_MEASURED)
    del steering
    for number in (1, 2):
        task = f"mco-an{number}"
        plan.change(
            task,
            scope=f"forfait annuel réestimé au MTBF mesuré : {_MEASURED.figures()}",
        )
        found.append(_estimated(task, "l2", "hours", str(repair.hours)))
        found.append(_estimated(task, "l3", "quantity", str(parts.quantity)))
    found.append(_estimated("liv-rmco", "l1", "quantity", str(_MEASURED.stock)))
    return found


def _estimated(task: str, line: str, figure: str, value: str) -> dict[str, object]:
    reason = f"MTBF mesuré de {_MEASURED.mtbf} heures"
    return {"op": "estimate", "task": task, "line": line, figure: value, "reason": reason}


def _when(month: int, day: int | str = "first_monday", hour: int = 9) -> dict[str, object]:
    return {"month": month, "day": day, "hour": hour}


def _changes(writer: Writer, before: Plan, after: Plan) -> list[dict[str, object]]:
    """Write the changes between two plans, a task removed with its summary left unsaid."""
    gone = {key for key in before.items if key not in after.items}
    return [
        change
        for change in writer.changes(before, after)
        if not (change["op"] == "remove" and before.items[str(change["task"])].parent in gone)
    ]


def _declare(risk: Risk, budget: float, writer: Writer) -> dict[str, object]:
    role = risk.role
    line = Line(
        "l1",
        demodrone.ROLE_LABELS[role],
        role=role,
        hours=round(risk.share * budget / writer.rate(role)),
        subproject=demodrone.ROLE_SUBPROJECT[role],
    )
    return {
        "op": "declare",
        "key": risk.key,
        "label": risk.label,
        "description": risk.description,
        "mitigation": risk.mitigation,
        "probability": risk.probability,
        "provision_task": "recette",
        "subproject": demodrone.ROLE_SUBPROJECT[role],
        "tasks": [
            {
                "key": f"r-{risk.key}",
                "label": risk.work,
                "duration": "20d",
                "links": [{"after": risk.after, "lag": "0d"}],
                "description": f"Périmètre : {risk.work.lower()}.",
                "lines": [writer.line(line)],
            }
        ],
    }


def _reviewed(key: str, probability: str) -> dict[str, object]:
    state = "identified" if probability != "0" else "dismissed"
    return {"op": "review", "key": key, "probability": probability, "state": state}


def _review(plan: Plan, month: int, budget: float, writer: Writer) -> dict[str, object]:
    before = plan.copy()
    if month in GLIDES:
        GLIDES[month](plan)
    estimates = [
        {"op": "estimate", "task": task, "line": line, "hours": str(hours), "reason": reason}
        for task, line, hours, reason in ESTIMATES.get(month, ())
    ]
    support = _support_again(plan) if month == MTBF_MONTH else []
    changes = _changes(writer, before, plan) + estimates + support
    risks: list[dict[str, object]] = [
        _declare(each, budget, writer) for each in DISCOVERED.get(month, ())
    ]
    if month in OCCURRENCES:
        risks.append({"op": "occur", "key": OCCURRENCES[month]})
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


def _events(writer: Writer) -> list[dict[str, object]]:
    first = demostation.first_offer()
    second = demostation.second_offer()
    third = demostation.third_offer()
    budget = writer.budget(third)
    events: list[dict[str, object]] = [
        {
            "type": "offer",
            "at": _when(ORDER_MONTH - 4),
            "name": "Offre v1",
            "description": OFFER_V1,
            "changes": [writer.add(first, key) for key in first.items],
            "risks": [_declare(each, budget, writer) for each in (*INITIAL, IN_HOUSE)],
        },
        {
            "type": "offer",
            "at": _when(ORDER_MONTH - 3),
            "name": "Offre v2",
            "description": OFFER_V2,
            "changes": _changes(writer, first, second),
            "risks": [_reviewed(IN_HOUSE.key, "0"), _declare(DEPENDENCE, budget, writer)],
        },
        {
            "type": "offer",
            "at": _when(ORDER_MONTH - 1),
            "name": "Offre v3",
            "description": OFFER_V3,
            "changes": _changes(writer, second, third),
            "risks": [_declare(PARALLEL, budget, writer)],
        },
        {"type": "order", "at": _when(ORDER_MONTH, 10)},
    ]
    plan = third
    for month in range(1, REVIEW_COUNT + 1):
        events.append(_review(plan, month, budget, writer))
        if month == AMENDMENT_MONTH:
            amended = plan.copy()
            demostation.affirm(amended)
            events.append(
                {
                    "type": "amendment",
                    "at": _when(ORDER_MONTH + month, 20),
                    "label": "Avenant n°1",
                    "name": "Avenant n°1",
                    "description": "Affermissement des deux tranches optionnelles : production "
                    "en série des 40 équipements et maintien en conditions opérationnelles au "
                    f"forfait annuel, sur deux ans. {_PREDICTED.figures()}.",
                    "changes": _changes(writer, plan, amended),
                }
            )
            plan = amended
    events.append(_draft(plan, writer))
    return events


def _draft(plan: Plan, writer: Writer) -> dict[str, object]:
    before = plan.copy()
    plan.add(
        demostation.Item(
            "seconde-source",
            "Qualification d'une seconde source de connecteurs durcis",
            parent="serie-prod",
            scope="essais d'un second fournisseur pour la fin de la série et le soutien",
            produces=("Dossier de qualification de la seconde source",),
            after=links("lot2-rec"),
            days=2 * WEEK,
            lines=demodrone.labour("ING-CARTE:60,ING-QPROD:24"),
        )
    )
    return {
        "type": "draft",
        "at": _when(0, "first_monday", 15),
        "changes": _changes(writer, before, plan),
    }


def project(writer: Writer) -> dict[str, object]:
    """Give the project as its file describes it."""
    return {
        "key": "station",
        "seed": 2511,
        "project": {
            "label": "Station de communication tactique",
            "client": CLIENT,
            "description": DESCRIPTION,
            "activity": "DA",
            "code": CODE,
            "code_at": "creation",
            "inflation_rate": "0.02",
            "win_probability": "0.6",
        },
        "created": _when(ORDER_MONTH - 6, 5),
        "planning_start": _when(ORDER_MONTH, 12),
        "contributors": [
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
                    for item, package, name, held in demostation.ORDER_ITEMS
                    if package == key
                ]
                or [{"key": f"{key}-poste", "label": label}],
            }
            for key, label in demostation.PACKAGES
        ],
        "timelines": [{"key": "jalons", "label": "Jalons du cycle"}],
        "events": _events(writer),
    }
