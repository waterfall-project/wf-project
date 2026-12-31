# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The story of the flight recorder: five offers, the order, a review a month, a draft.

Dates are relative to the month the set is anchored at: the project created 40 months before it,
five offers in thirteen months, the order 26 months before the anchor, a review on the first
Monday of each month since, the last one at the anchor: the project is half way through. Two
amendments add what the client asks for. The fire test of the mock-up of the capsule fails before
the CDR: the thermal protection is designed again, a second mock-up passes the test, and the CDR
is pronounced four months late, the software launched without waiting for it. The two optional
tranches — the series and the support in service — are in every offer and in the reference; the
client has affirmed neither, so no review touches them: they wait past the PRR, without progress
nor actual cost.
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from wftools import demodrone, demorecorder
from wftools.demoplan import MONTH, WEEK, Item, Line, Plan, links
from wftools.demorecorderrisks import (
    DAYS,
    DISCOVERED,
    FORWARD,
    IN_HOUSE,
    INITIAL,
    LABORATORY,
    OCCURRENCES,
    PROTOTYPES,
    REUSE,
    REVIEWS,
    SECOND_ROLE,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from wftools.demodronerisks import Risk
    from wftools.demojson import Writer

ORDER_MONTH = -26
REVIEW_COUNT = 26
# The months of the offers before the order, the first one first.
OFFER_MONTHS = (13, 10, 7, 4, 1)
CODE = "DA.2306"
CLIENT = "Aéronefs Tramontane"
# The review that says the fire test has failed, and the one that says the second one has passed.
FAILURE_MONTH = 21
SECOND_TEST_MONTH = 25

_SUPPORT = demorecorder.support()


def description(writer: Writer) -> str:
    """Give the description of the project, its optional tranches priced as the plan bears them."""
    yearly = _SUPPORT.yearly(writer.rate("ING-SOUT"), writer.rate("TECH-ESSAI"))
    stock = _SUPPORT.stock * demorecorder.SPARE_PRICE
    reference = demorecorder.fifth_offer()
    series = round(writer.budget(demorecorder.tranche(reference, "lot-opt-serie")))
    return (
        "Étude, qualification et premier de série d'un enregistreur de vol — données de vol et "
        "voix du poste de pilotage dans un même équipement, mémoire sous capsule protégée — "
        "pour l'avion régional Autan 90 : quatorze mois d'offre, quatre ans de réalisation. "
        "Tranche ferme jusqu'au premier de série ; tranche optionnelle de production en série "
        f"de {demorecorder.UNITS} enregistreurs ({demorecorder.AIRCRAFT} avions, deux par "
        f"avion) en {demorecorder.SERIES_LOTS} lots de {demorecorder.LOT_SIZE}, et tranche "
        "optionnelle de maintien en conditions opérationnelles au forfait annuel, sur "
        f"{demorecorder.SUPPORT_YEARS} ans. Les deux tranches, non affermies, figurent au plan, "
        "chacune dans son lot, après la PRR : ni avancement, ni coût réel tant que le client "
        "ne les commande pas. "
        "Les essais de qualification, de survie à l'accident compris, sont sous-traités. "
        f"Série : {_euros(series)}. "
        f"Paramètres du soutien : {_SUPPORT.figures()} ; soit un forfait annuel de "
        f"{_euros(yearly)} et un stock initial de {_euros(stock)}."
    )


def _euros(amount: int) -> str:
    return f"{amount:,} €".replace(",", " ")


OFFER_V1 = (
    "Première offre. Hypothèses de chiffrage : tout est fait en interne, y compris les moyens "
    "des essais de survie à l'accident (four d'essai au feu, banc de choc, cuve d'immersion), "
    "l'environnement seul étant confié à un laboratoire ; carte d'acquisition neuve ; trois "
    "prototypes ; taux de l'activité Défense et Aéronautique, inflation de 2 % par an. "
    "Hypothèses de planification : 52 mois de la commande à la recette, approvisionnements "
    "longs commandés à la CDR, premier article après la qualification. Tranches "
    f"optionnelles, chacune dans son lot : série de {demorecorder.UNITS} enregistreurs en "
    f"{demorecorder.SERIES_LOTS} lots de {demorecorder.LOT_SIZE}, approvisionnée à la PRR ; "
    f"maintien en conditions opérationnelles de {demorecorder.SUPPORT_YEARS} ans au forfait "
    f"annuel ({_SUPPORT.figures()})."
)
OFFER_V2 = (
    "Optimisation budgétaire : les essais de survie à l'accident sont confiés au Laboratoire "
    "Essais Montbrun, déjà retenu pour l'environnement, au lieu de moyens réalisés en interne. "
    "Le four, le banc de choc, leurs tâches et le risque de leur mise au point sont retirés ; "
    "le contrat du laboratoire passe de 250 000 € à 430 000 €, et un risque de disponibilité "
    "du laboratoire entre. Planning et autres hypothèses inchangés."
)
OFFER_V3 = (
    "Optimisation budgétaire : la carte d'acquisition de l'enregistreur de la génération "
    "précédente est réutilisée, adaptée aux bus du nouvel avion, au lieu d'une carte neuve. "
    "L'étude, la spécification, la conception et la justification de la carte sont retirées, "
    "le bloc FPGA d'acquisition et la validation sont allégés ; un risque de compatibilité de "
    "la carte réutilisée entre. Planning inchangé."
)
OFFER_V4 = (
    "Optimisation de délai : les mémoires qualifiées, au délai de trente semaines, sont "
    "commandées à la PDR et non plus à la CDR, et le premier article est fabriqué en parallèle "
    "de la qualification, dès la TRR. La recette est avancée de trois mois et demi, un "
    "trimestre de pilotage est économisé ; deux risques entrent : mémoires à reprendre si la "
    "définition évolue, premier article à reprendre après la qualification."
)
OFFER_V5 = (
    "Dernière offre, après négociation. Optimisation budgétaire : deux prototypes au lieu de "
    "trois — approvisionnements, câblage et capsules réduits d'autant — et documentation "
    "utilisateur reprise de celle de la génération précédente. Un risque d'indisponibilité "
    "d'un prototype pendant les essais entre. Planning de la quatrième offre inchangé : "
    "48 mois de la commande à la recette. Les deux tranches optionnelles sont celles de la "
    "première offre, inchangées. C'est l'offre retenue, la référence du projet : la commande "
    "porte la tranche ferme, les tranches optionnelles restent au plan sans être affermies."
)

AMENDMENT_1 = (
    "Le client demande l'enregistrement des messages de la liaison de données échangés avec "
    "le contrôle aérien, que la réglementation rendra obligatoire sur l'avion : interface et "
    "spécification, composant logiciel en trois lots, restitution dans l'outil de dépouillement, "
    "validation. L'interface s'ajoute à l'ICD : la PDR est décalée de deux semaines, acceptées "
    "par le client."
)
AMENDMENT_2 = (
    "Le client demande un port de déchargement rapide au sol, pour relire un vol complet sans "
    "déposer l'enregistreur : ajout à la carte de traitement, composant logiciel, lot de plus "
    "dans l'outil de dépouillement, validation. La CDR n'est pas déplacée."
)

# Month after the order -> what the review says.
NOTES = {
    1: "Lancement tenu ; plans de management émis, analyse du besoin et de la réglementation "
    "engagée avec l'avionneur.",
    2: "Analyse du besoin bouclée. L'inventaire des paramètres et des voies avance plus vite "
    "que prévu grâce aux ateliers tenus chez l'avionneur.",
    3: "La relecture de la STB est prolongée d'une semaine : le client commente les exigences "
    "de survie à l'accident. Son analyse de sécurité ouvre deux risques : protection des "
    "enregistrements et bilan de masse.",
    4: "STB consolidée ; matrice de conformité et plans en cours, la SRR se prépare.",
    5: "Dossier de la SRR remis au client, qui le relit : la revue se tient dans le mois.",
    6: "SRR prononcée, avec la semaine de retard de la STB. Architecture système et études "
    "préliminaires engagées ; l'étude de la réserve d'énergie est bouclée avec une semaine "
    "d'avance.",
    7: "Les essais d'isolants sur éprouvettes donnent une marge thermique plus faible "
    "qu'espéré : le risque d'échec de l'essai de tenue au feu est relevé à 45 %. Le client "
    "demande l'enregistrement des messages de la liaison de données : avenant en préparation.",
    8: "Avenant n°1 signé. Un risque s'ouvre sur le format des messages, que l'avionneur n'a "
    "pas figé. Architecture système revue, interfaces en cours.",
    9: "Interfaces de l'avion et spécifications des sous-ensembles émises. L'isolant retenu "
    "n'a qu'un fabricant : risque ouvert, second isolant à l'essai. Le dossier de "
    "justification préliminaire est réestimé : il couvre la liaison de données.",
    10: "ICD complet, liaison de données comprise : le risque d'interfaces instables est "
    "écarté. Dossier de justification préliminaire en cours.",
    11: "Dossier de la PDR remis au client. Le laboratoire d'essais est choisi et son contrat "
    "signé.",
    12: "PDR prononcée, avec les deux semaines de l'avenant. La maquette de compression audio "
    "est concluante ; risques de masse, de compétence FPGA et de qualité audio écartés. "
    "Les mémoires qualifiées sont commandées ; la conception détaillée est lancée, et "
    "l'architecture logicielle ira plus vite que prévu.",
    13: "Conception détaillée en cours sur la capsule, les cartes, le FPGA et le logiciel. "
    "La carte d'acquisition réutilisée est compatible : risque écarté. La revue de la "
    "capsule demande un toron blindé vers le boîtier : travail non prévu, ajouté aux câblages.",
    14: "Le contrôleur de mémoire du FPGA est plus complexe que chiffré : une semaine et des "
    "heures de plus. Le client demande un port de déchargement rapide : avenant n°2 en "
    "préparation. Risques de sécurité et de format des messages écartés.",
    15: "Avenant n°2 signé. Le risque d'obsolescence survient : le fabricant arrête la mémoire "
    "retenue. La carte mémoire est reprise autour du composant de substitution, et la "
    "livraison des mémoires est repoussée de quatre semaines, sans effet sur la CDR.",
    16: "Plans de la capsule émis, pièces de la maquette commandées. AMDEC bouclée, dossier "
    "de définition en cours ; la réserve d'énergie tient l'autonomie à froid, risque écarté. "
    "Le DJD prendra une semaine de plus, pour justifier le port de déchargement.",
    17: "Dossier de définition émis. La maquette de la chaîne d'acquisition, sur carte "
    "d'évaluation, est en avance d'une semaine.",
    18: "Dossier de justification et dossier de fabrication du prototype émis. Les mémoires "
    "de substitution sont confirmées par le fournisseur. Les cas de tests du logiciel, "
    "repris de la maquette, demanderont une semaine de moins.",
    19: "Les mesures sur maquette sont étendues à la reprise après coupure : réestimation. "
    "Un nouvel essai sur éprouvette, à l'épaisseur d'isolant de la définition, donne une "
    "marge nulle : le risque d'échec de l'essai de tenue au feu est relevé à 50 %. Les "
    "pièces de la maquette de la capsule arrivent.",
    20: "Mesures de performances sur maquette conformes. La maquette de la capsule est en "
    "fin d'assemblage : les essais de développement se tiennent ce mois-ci au laboratoire.",
    21: "L'essai de tenue au feu de la maquette échoue : après l'heure de flamme à 1 100 °C, "
    "la mémoire a dépassé sa température admise et les données ne sont plus relues ; l'essai "
    "de choc était conforme. Le risque survient : la protection thermique est reprise, une "
    "seconde maquette et un nouvel essai sont planifiés, et la CDR, qui attend la définition "
    "de la capsule, glisse de quatre mois. Le développement logiciel et le banc d'essais sont "
    "lancés sans l'attendre. Deux trimestres de pilotage sont ajoutés.",
    22: "Expertise de la maquette terminée : l'isolant s'est tassé sous la flamme. La reprise "
    "épaissit l'isolant et ajoute un écran ; les pièces de la seconde maquette sont "
    "commandées à la fin de la reprise, ce mois-ci. Un risque de masse s'ouvre. Le "
    "développement logiciel est lancé.",
    23: "Protection thermique reprise ; les pièces de la seconde maquette sont en fabrication "
    "chez le fournisseur. Les lots logiciels sont livrés les uns après les autres ; le banc "
    "d'essais est en réalisation, avec une semaine d'avance.",
    24: "Pièces reçues, seconde maquette en fin d'assemblage : le nouvel essai de tenue au feu "
    "se tient ce mois-ci au laboratoire. Les tests unitaires du logiciel s'achèvent.",
    25: "Le nouvel essai de tenue au feu est réussi : la mémoire reste 30 °C sous sa "
    "température admise et les données sont relues. Le risque de second échec est écarté ; "
    "les pièces des capsules de qualification sont commandées sans attendre la CDR. "
    "Intégration logicielle en cours, banc d'essais recetté.",
    26: "CDR prononcée, quatre mois et demi après sa date de référence. La fabrication des "
    "prototypes s'engage ; le logiciel, lancé avant la revue, est en vérification. La TRR "
    "est attendue avec plus de trois mois de retard : un plan de rattrapage est à l'étude, "
    "dans la révision ouverte.",
}
# Month -> what was spent against what was estimated.
FACTORS = {
    3: "1.01",
    14: "1.03",
    15: "1.04",
    16: "1.02",
    21: "1.05",
    22: "1.07",
    23: "1.06",
    24: "1.04",
    25: "1.03",
    26: "1.02",
}
FACTOR = "0.99"

# What the software and the bench wait for, once launched before the CDR.
_LAUNCHED = (
    "dev-acq-lot1",
    "dev-aud-lot1",
    "dev-mem-lot1",
    "dev-bit",
    "dev-sol-lot1",
    "dev-dlk-lot1",
    "dev-dech",
    "banc-conc",
)


def _days(plan: Plan, *keys: str, days: int) -> None:
    for key in keys:
        plan.change(key, days=days)


def _lead_time(plan: Plan, key: str, weeks: tuple[int, int], said: str) -> None:
    """Change the lead time of a supplier: the link of the delivery, and the note of the order."""
    promised, revised = weeks
    moved = "porté" if revised > promised else "ramené"
    plan.change(f"liv-{key}", after=((f"cmd-{key}", revised * WEEK),))
    plan.change(
        f"cmd-{key}",
        note=f"AR reçu le {{fin}} — délai {promised} semaines. {said} : délai {moved} à "
        f"{revised} semaines.",
    )


def _split(plan: Plan, key: str, extra: tuple[str, str, str, str]) -> None:
    """Make a task not started a summary: its own work, and work nobody had planned."""
    held = plan.items[key]
    suffix, label, roles, produced = extra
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
            scope=f"travail non prévu : {label[:1].lower()}{label[1:]}",
            produces=(produced,),
            after=((f"{key}-base", 0),),
            days=WEEK,
            lines=demodrone.labour(roles),
        )
    )


def _advance_parameters(plan: Plan) -> None:
    _days(plan, "params", days=15)


def _late_requirements(plan: Plan) -> None:
    _days(plan, "stb-revue", days=15)


def _advance_energy(plan: Plan) -> None:
    _days(plan, "et-ener", days=10)


def _advance_software_design(plan: Plan) -> None:
    _days(plan, "log-arch", days=15)


def _late_memory_controller(plan: Plan) -> None:
    _days(plan, "fpga-conc-mem", days=15)


def _substitute_memory(plan: Plan) -> None:
    _lead_time(plan, "mem", (30, 34), "AR révisé, mémoire de substitution")


def _unplanned_harness(plan: Plan) -> None:
    _split(
        plan,
        "harn",
        (
            "caps",
            "Toron blindé de liaison à la capsule",
            "TECH-PROJ:40,ING-CARTE:20",
            "Plan du toron de liaison à la capsule",
        ),
    )


def _late_justification(plan: Plan) -> None:
    _days(plan, "djd", days=25)


def _advance_mock_up(plan: Plan) -> None:
    _days(plan, "maq-acq", days=25)


def _advance_test_cases(plan: Plan) -> None:
    _days(plan, "cas-log", days=15)


def _advance_bench(plan: Plan) -> None:
    _days(plan, "banc-real", days=25)


def _fire_test_failed(plan: Plan) -> None:
    """Plan the second mock-up, and launch the software and the bench before the CDR."""
    demorecorder.second_mock_up(plan)
    plan.add(
        Item(
            "dec-dev",
            "Lancement anticipé du développement logiciel et du banc d'essais",
            parent="dev",
            milestone=True,
            after=links("caps-ess-dep+20"),
            produces=("Décision de lancement anticipé du logiciel et du banc",),
            note="Décision prise à la revue qui suit l'échec de l'essai de tenue au feu : la "
            "capsule seule est en cause, le logiciel et le banc n'attendent pas la CDR.",
        )
    )
    for key in _LAUNCHED:
        demorecorder.unlink(plan, key, "cdr")
        demorecorder.link(plan, key, "dec-dev")


def _second_mock_up_ordered(plan: Plan) -> None:
    # The parts are ordered once the thermal protection is designed again: the risk occurred.
    plan.change("cmd-isol", after=links("r-feu"))


def _capsules_ordered(plan: Plan) -> None:
    plan.change("cmd-capsq", after=links("rep-feu-dep"))


# Month after the order -> what changes in the plan at its review.
GLIDES: dict[int, Callable[[Plan], None]] = {
    2: _advance_parameters,
    3: _late_requirements,
    6: _advance_energy,
    12: _advance_software_design,
    13: _unplanned_harness,
    14: _late_memory_controller,
    15: _substitute_memory,
    16: _late_justification,
    17: _advance_mock_up,
    18: _advance_test_cases,
    FAILURE_MONTH: _fire_test_failed,
    22: _second_mock_up_ordered,
    23: _advance_bench,
    SECOND_TEST_MONTH: _capsules_ordered,
}
# Month after the order -> the lines reestimated: task, line, hours, why.
ESTIMATES: dict[int, tuple[tuple[str, str, int, str], ...]] = {
    9: (("just-prel", "l1", 210, "Justification de la liaison de données ajoutée"),),
    14: (("fpga-conc-mem", "l1", 300, "Contrôleur de mémoire plus complexe que chiffré"),),
    19: (("maq-perf", "l1", 150, "Mesures de reprise après coupure ajoutées"),),
    22: (("caps-synth", "l1", 70, "Synthèse reprise sur les deux essais de tenue au feu"),),
    24: (("rep-feu-essai", "l1", 90, "Instrumentation renforcée de la seconde maquette"),),
}
# Month after the order -> the amendment merged after its review: day, label, what, how.
AMENDMENTS: dict[int, tuple[int, str, str, Callable[[Plan], None]]] = {
    7: (20, "Avenant n°1", AMENDMENT_1, demorecorder.record_messages),
    14: (12, "Avenant n°2", AMENDMENT_2, demorecorder.fast_download),
}


@dataclass(frozen=True, slots=True)
class Story:
    """The events of the project, and its plan as each review leaves it, by month."""

    events: list[dict[str, object]]
    plans: dict[int, Plan]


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


def own_estimate(risk: Risk, budget: float, writer: Writer) -> Item:
    """Give the task a risk would add: its severity, a share of the budget, as hours of work."""
    second = SECOND_ROLE.get(risk.key)
    parts = [(risk.role, 1.0)] if second is None else [(risk.role, 1 - second[1]), second]
    lines = tuple(
        Line(
            f"l{rank}",
            demodrone.ROLE_LABELS[role],
            role=role,
            hours=round(risk.share * part * budget / writer.rate(role)),
            subproject=demodrone.ROLE_SUBPROJECT[role],
        )
        for rank, (role, part) in enumerate(parts, start=1)
    )
    return Item(
        f"r-{risk.key}",
        risk.work,
        scope=risk.work[:1].lower() + risk.work[1:],
        produces=(f"Dossier de traitement du risque : {risk.label[:1].lower()}{risk.label[1:]}",),
        after=links(risk.after),
        days=DAYS.get(risk.key, MONTH),
        lines=lines,
    )


@dataclass(slots=True)
class _Telling:
    """What the events are written with: the prices, and the own estimates of the risks."""

    writer: Writer
    budget: float
    declared: dict[str, Item]

    def declare(self, plan: Plan, risk: Risk) -> dict[str, object]:
        """Write a risk declared, its own estimate described as a task of the plan would be."""
        item = own_estimate(risk, self.budget, self.writer)
        self.declared[risk.key] = item
        held = plan.copy()
        held.add(item)
        return {
            "op": "declare",
            "key": risk.key,
            "label": risk.label,
            "description": risk.description,
            "mitigation": risk.mitigation,
            "probability": risk.probability,
            "provision_task": "recette",
            "subproject": demodrone.ROLE_SUBPROJECT[risk.role],
            "tasks": [self.writer.task(held, item.key)],
        }

    def review(self, plan: Plan, month: int) -> dict[str, object]:
        """Write the review of a month, and leave the plan as it leaves it."""
        before = plan.copy()
        if month in GLIDES:
            GLIDES[month](plan)
        estimates: list[dict[str, object]] = [
            {"op": "estimate", "task": task, "line": line, "hours": str(hours), "reason": reason}
            for task, line, hours, reason in ESTIMATES.get(month, ())
        ]
        changes = _changes(self.writer, before, plan) + estimates
        risks = [self.declare(plan, each) for each in DISCOVERED.get(month, ())]
        if month in OCCURRENCES:
            risks.append({"op": "occur", "key": OCCURRENCES[month]})
            # The own estimate of the risk is merged: its task is one of the plan from now on.
            plan.add(self.declared[OCCURRENCES[month]])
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

    def offers(self, plans: tuple[Plan, ...]) -> list[dict[str, object]]:
        """Write the five offers, each from the plan of the one before."""
        first, second, third, fourth, fifth = plans
        told = (
            (OFFER_V1, [self.declare(first, each) for each in (*INITIAL, IN_HOUSE)]),
            (OFFER_V2, [_reviewed(IN_HOUSE.key, "0"), self.declare(second, LABORATORY)]),
            (OFFER_V3, [self.declare(third, REUSE)]),
            (OFFER_V4, [self.declare(fourth, each) for each in FORWARD]),
            (OFFER_V5, [self.declare(fifth, PROTOTYPES)]),
        )
        events: list[dict[str, object]] = []
        before: Plan | None = None
        for rank, (plan, (said, risks)) in enumerate(zip(plans, told, strict=True), start=1):
            changes = (
                [self.writer.add(plan, key) for key in plan.items]
                if before is None
                else _changes(self.writer, before, plan)
            )
            events.append(
                {
                    "type": "offer",
                    "at": _when(ORDER_MONTH - OFFER_MONTHS[rank - 1]),
                    "name": f"Offre v{rank}",
                    "description": said,
                    "changes": changes,
                    "risks": risks,
                }
            )
            before = plan
        return events


def _reviewed(key: str, probability: str) -> dict[str, object]:
    state = "identified" if probability != "0" else "dismissed"
    return {"op": "review", "key": key, "probability": probability, "state": state}


def _catch_up(plan: Plan) -> None:
    """Plan what the open revision studies: the capsules in two deliveries, two teams."""
    _lead_time(plan, "capsq", (28, 22), "Livraison en deux lots à l'étude avec le fournisseur")
    plan.change("int-hw-audio", after=links("int-hw-charg"))
    plan.change("int-hw-caps", after=links("int-hw-acq int-hw-audio"))
    _days(plan, "essais-prel", days=15)


def story(writer: Writer) -> Story:
    """Tell the project: its events, and its plan as each review leaves it."""
    offered = (
        demorecorder.first_offer(),
        demorecorder.second_offer(),
        demorecorder.third_offer(),
        demorecorder.fourth_offer(),
        demorecorder.fifth_offer(),
    )
    plan = offered[-1].copy()
    # The risks are those of the firm tranche: its budget sizes them, as the station's.
    telling = _Telling(writer, writer.budget(demorecorder.firm(plan)), {})
    events = telling.offers(offered)
    events.append({"type": "order", "at": _when(ORDER_MONTH, 10)})
    plans: dict[int, Plan] = {0: plan.copy()}
    for month in range(1, REVIEW_COUNT + 1):
        events.append(telling.review(plan, month))
        plans[month] = plan.copy()
        if month in AMENDMENTS:
            day, label, said, amend = AMENDMENTS[month]
            before = plan.copy()
            amend(plan)
            events.append(
                {
                    "type": "amendment",
                    "at": _when(ORDER_MONTH + month, day),
                    "label": label,
                    "name": label,
                    "description": said,
                    "changes": _changes(writer, before, plan),
                }
            )
    before = plan.copy()
    _catch_up(plan)
    events.append(
        {
            "type": "draft",
            "at": _when(0, "first_monday", 15),
            "changes": _changes(writer, before, plan),
        }
    )
    plans[REVIEW_COUNT + 1] = plan.copy()
    return Story(events, plans)


def project(writer: Writer) -> dict[str, object]:
    """Give the project as its file describes it."""
    return {
        "key": "enregistreur",
        "seed": 2306,
        "project": {
            "label": "Enregistreur de vol",
            "client": CLIENT,
            "description": description(writer),
            "activity": "DA",
            "code": CODE,
            "code_at": "creation",
            "inflation_rate": "0.02",
            "win_probability": "0.5",
        },
        "created": _when(ORDER_MONTH - OFFER_MONTHS[0] - 1, 5),
        "planning_start": _when(ORDER_MONTH, 12),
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
                    for item, package, name, held in demorecorder.ORDER_ITEMS
                    if package == key
                ],
            }
            for key, label in demorecorder.PACKAGES
        ],
        "timelines": [{"key": "jalons", "label": "Jalons du cycle"}],
        "events": story(writer).events,
    }
