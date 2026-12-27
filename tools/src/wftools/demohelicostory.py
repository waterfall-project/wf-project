# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The story of the helicopter health monitoring system: four offers marked, a fifth in progress.

The affair is an offer, and stays one: no order, no reference, no actual cost, no monthly review.
Dates are relative to the month the set is anchored at: the project is created fourteen months
before it, an offer is marked every three months, and the fifth round is open. Its code is entered
with the order, which has not come: the project bears none. In the round in progress the lines of
the software subproject bear no hours: the service prices them again in the exported estimate.
"""

from dataclasses import replace
from typing import TYPE_CHECKING

from wftools import demodrone, demohelico
from wftools.demohelicorisks import DECLARED, IN_HOUSE, INITIAL, REVIEWS
from wftools.demoplan import Line, links

if TYPE_CHECKING:
    from wftools.demodronerisks import Risk
    from wftools.demojson import Writer
    from wftools.demoplan import Plan

CREATED_MONTH = -14
# The month of each round marked, before the anchor, and the day of the month it is marked on.
ROUNDS = {1: (-12, 15), 2: (-9, 12), 3: (-6, 18), 4: (-3, 9)}
# The round in progress is opened the month before the anchor: whatever the day the set is loaded
# on, it is past.
DRAFT = (-1, 24)
# The planning starts on the day the order is expected.
EXPECTED_ORDER = (3, 1)
# The code the format asks for; the order alone enters it, and the subprojects are prefixed by it.
PROVISIONAL_CODE = "HUMS"
SOFTWARE = "LOG"
CLIENT = "Belmoriac Hélicoptères"

_SUBCONTRACTED = f"{demohelico.SENSORS.amount:,}".replace(",", " ")
_FIRST = demohelico.support(demohelico.FIRST.fleet)
_FOURTH = demohelico.support(demohelico.FOURTH.fleet)

DESCRIPTION = (
    "Offre en cours de chiffrage : étude, qualification en vol et premier de série d'un système "
    "de surveillance d'état pour l'hélicoptère de manœuvre Engoulevent — capteurs de vibrations "
    "et d'usure, calculateur embarqué, station sol d'analyse. L'offre dure depuis "
    "quatorze mois : quatre tours sont marqués, le cinquième est ouvert ; la commande n'est pas "
    "reçue, et le projet n'a ni code, ni référence. Tranche ferme jusqu'au premier de série ; "
    f"tranche optionnelle de production en série de {demohelico.FOURTH.fleet} ensembles embarqués "
    "et tranche optionnelle de maintien en conditions opérationnelles au forfait annuel, sur "
    f"{demohelico.FOURTH.support_years} ans. Paramètres du soutien : {_FOURTH.figures()}. Tour en "
    "cours : le client demande le déchargement des données de vol par liaison sans fil ; le "
    "service Logiciel reprend son chiffrage dans le devis exporté, et les charges de ses lignes "
    "sont à zéro en attendant son réimport."
)


def _offer_v1(plan: Plan) -> str:
    return (
        "Première offre. Hypothèses de chiffrage : tout est développé en interne, capteurs de "
        "particules d'huile et accéléromètres compris, avec leur banc d'huile et leur pot "
        "vibrant ; station sol hébergée par Acme ; taux de l'activité Défense et Aéronautique, "
        "inflation de 2 % par an ; essais d'environnement d'après un devis de laboratoire, "
        "hélicoptère d'essai prêté par le client et mis en œuvre par un atelier agréé. "
        f"Hypothèses de planification : {round(demohelico.months(plan))} mois de la commande à "
        "la recette ; un seul ensemble prototype, qui vole puis passe en qualification ; premier "
        f"article après la qualification. Tranches optionnelles : série de "
        f"{demohelico.FIRST.fleet} ensembles embarqués, soutien de "
        f"{demohelico.FIRST.support_years} ans au forfait annuel ({_FIRST.figures()})."
    )


def _offer_v2(plan: Plan) -> str:
    del plan
    return (
        "Optimisation budgétaire : les capteurs ne sont plus développés en interne. Des "
        "accéléromètres et des capteurs de particules déjà qualifiés pour l'aéronautique sont "
        "achetés, leur adaptation et leur qualification étant sous-traitées à Capteurs Orvane "
        f"({_SUBCONTRACTED} €). Les tâches internes des capteurs, leur banc d'huile et le risque "
        "de leur mise au point sont retirés ; la sous-traitance, ses jalons et un risque de "
        "dépendance au fournisseur entrent. Hypothèses de planification inchangées."
    )


def _offer_v3(plan: Plan) -> str:
    return (
        "Optimisation de délai : un second ensemble prototype est approvisionné, et la "
        "qualification d'environnement se mène pendant les campagnes de vols au lieu de les "
        "suivre ; l'hélicoptère d'essai est équipé pendant la validation au sol, et le premier "
        "article démarre au rapport d'essais en vol sans attendre la QR. "
        f"{round(demohelico.months(plan))} mois de la commande à la recette. Un semestre de "
        "pilotage en moins paie le second ensemble ; la couverture des risques monte d'un risque "
        "de reprise de la qualification, et la disponibilité de l'hélicoptère pèse davantage."
    )


def _offer_v4(plan: Plan) -> str:
    return (
        "Offre négociée, optimisation budgétaire. Hypothèses convenues avec le client : il "
        "fournit sa base de signatures vibratoires, ce qui réduit la première campagne de vols "
        "et le réglage des seuils ; il héberge la station sol sur ses moyens ; il porte la "
        "navigabilité de l'installation ; il garantit les créneaux de l'hélicoptère d'essai et "
        "accepte le bilan de masse. La flotte passe de "
        f"{demohelico.FIRST.fleet} à {demohelico.FOURTH.fleet} appareils et le soutien de "
        f"{demohelico.FIRST.support_years} à {demohelico.FOURTH.support_years} ans "
        f"({_FOURTH.figures()}). {round(demohelico.months(plan))} mois de la commande à la "
        "recette. Risques de navigabilité et de masse écartés, risques des seuils et de "
        "disponibilité réduits."
    )


_DESCRIBED = {1: _offer_v1, 2: _offer_v2, 3: _offer_v3, 4: _offer_v4}


def plans() -> dict[int, Plan]:
    """Give the plan of each round: the four marked, then the one in progress."""
    found = {
        1: demohelico.offer(demohelico.FIRST),
        2: demohelico.offer(demohelico.SECOND),
        3: demohelico.offer(demohelico.THIRD),
        4: demohelico.offer(demohelico.FOURTH),
    }
    found[5] = in_progress(found[4])
    return found


def in_progress(marked: Plan) -> Plan:
    """Give the plan of the round in progress: the wireless unloading, the software unpriced."""
    plan = marked.copy()
    plan.add(
        demohelico.Item(
            "tele-itf",
            "Interface de déchargement sans fil",
            parent="cd-cartes",
            scope="module radio de bord, antenne, alimentation, coupure en vol",
            produces=("Dossier de l'interface de déchargement sans fil",),
            after=links("pdr"),
            days=30,
            lines=demodrone.labour("ING-CARTE:160,ING-VALID:60"),
        )
    )
    plan.add(
        demohelico.Item(
            "log-tele",
            "Conception du déchargement sans fil",
            parent="cd-log",
            scope="transfert à l'atterrissage, reprise sur coupure, chiffrement",
            produces=("Conception du déchargement sans fil",),
            after=links("log-arch"),
            days=30,
            lines=demodrone.labour("DEV:170,ING-SSI:60"),
        )
    )
    plan.add(
        demohelico.Item(
            "dev-tele",
            "Développement du déchargement sans fil",
            parent="dev-log",
            scope="transfert automatique à l'atterrissage, côté calculateur et côté station sol",
            produces=("Composant de déchargement sans fil",),
            after=links("log-tele tele-itf cdr"),
            days=40,
            lines=demodrone.labour("DEV:260"),
        )
    )
    plan.change("cdr", after=(*plan.items["cdr"].after, *links("log-tele tele-itf")))
    plan.change("tu-tests", after=(*plan.items["tu-tests"].after, *links("dev-tele")))
    for key, item in plan.items.items():
        emptied = tuple(
            replace(line, hours=0) if line.subproject == SOFTWARE else line for line in item.lines
        )
        if emptied != item.lines:
            plan.change(key, lines=emptied)
    return plan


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
                "duration": "40d",
                "links": [{"after": risk.after, "lag": "0d"}],
                "description": f"Périmètre : {risk.work.lower()}.",
                "lines": [writer.line(line)],
            }
        ],
    }


def _reviewed(key: str, probability: str) -> dict[str, object]:
    state = "identified" if probability != "0" else "dismissed"
    return {"op": "review", "key": key, "probability": probability, "state": state}


def _risks(number: int, budget: float, writer: Writer) -> list[dict[str, object]]:
    declared = (*INITIAL, IN_HOUSE) if number == 1 else DECLARED.get(number, ())
    found = [_reviewed(key, probability) for key, probability in REVIEWS.get(number, ())]
    return found + [_declare(each, budget, writer) for each in declared]


def _events(writer: Writer) -> list[dict[str, object]]:
    held = plans()
    budget = writer.budget(held[1])
    events: list[dict[str, object]] = []
    for number, (month, day) in ROUNDS.items():
        plan = held[number]
        changes = (
            [writer.add(plan, key) for key in plan.items]
            if number == 1
            else _changes(writer, held[number - 1], plan)
        )
        events.append(
            {
                "type": "offer",
                "at": _when(month, day),
                "name": f"Offre v{number}",
                "description": _DESCRIBED[number](plan),
                "changes": changes,
                "risks": _risks(number, budget, writer),
            }
        )
    last = len(ROUNDS)
    events.append(
        {
            "type": "draft",
            "at": _when(*DRAFT),
            "changes": _changes(writer, held[last], held[last + 1]),
            "risks": _risks(last + 1, budget, writer),
        }
    )
    return events


def project(writer: Writer) -> dict[str, object]:
    """Give the project as its file describes it."""
    return {
        "key": "helico",
        "seed": 2614,
        "project": {
            "label": "Système de surveillance d'état pour hélicoptère",
            "client": CLIENT,
            "description": DESCRIPTION,
            "activity": "DA",
            "code": PROVISIONAL_CODE,
            "code_at": "order",
            "inflation_rate": "0.02",
            "win_probability": "0.4",
        },
        "created": _when(CREATED_MONTH, 6),
        "planning_start": _when(*EXPECTED_ORDER),
        "contributors": [
            {"email": "claire.besson@acme.example", "kind": "project_manager"},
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
                    for item, package, name, held in demohelico.ORDER_ITEMS
                    if package == key
                ]
                or [{"key": f"{key}-poste", "label": label}],
            }
            for key, label in demohelico.PACKAGES
        ],
        "timelines": [{"key": "jalons", "label": "Jalons du cycle"}],
        "events": _events(writer),
    }
