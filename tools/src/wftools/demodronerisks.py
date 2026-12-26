# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The risks of the drone payload computer and the probabilities each review gives them.

The severity of a risk is its own estimate, sized here as a share of the budget of the project; the
probabilities are set so that what remains to cover, the sum of severity times probability, follows
the profile of the affair: about 15 % of the budget at the start, 20 % in preliminary design with
the risks it discovers, 10 % in detailed design, under 5 % at the end of integration, nought at
closure. One minor risk occurs; the others are dismissed.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Risk:
    """A risk: its share of the budget, its initial probability, the role of its own estimate."""

    key: str
    label: str
    description: str
    mitigation: str
    share: float
    probability: str
    role: str
    after: str
    work: str


INITIAL = (
    Risk(
        "obso",
        "Obsolescence d'un composant critique",
        "Un composant du calculateur passe en fin de vie avant la série.",
        "Achat de stock et composant de substitution identifié.",
        0.070,
        "0.35",
        "ING-CARTE",
        "pdr",
        "Reconception autour d'un composant de substitution",
    ),
    Risk(
        "therm",
        "Dissipation thermique insuffisante",
        "En plein soleil, le calculateur dépasse la température admise de ses composants.",
        "Étude thermique dès la conception préliminaire.",
        0.060,
        "0.30",
        "ING-CALC",
        "boit-therm",
        "Drain thermique et reprise du boîtier",
    ),
    Risk(
        "perf",
        "Performances de traitement non tenues",
        "La détection ne tient pas la cadence demandée sur la cible retenue.",
        "Maquette des algorithmes sur images réelles.",
        0.090,
        "0.35",
        "DEV",
        "log-trait",
        "Optimisation et portage sur l'accélérateur",
    ),
    Risk(
        "vib",
        "Tenue aux vibrations du porteur",
        "Les vibrations du drone dégradent les connexions internes.",
        "Calcul vibratoire et essais sur maquette.",
        0.050,
        "0.30",
        "ING-MECA",
        "boit-vib",
        "Renfort des fixations et amortisseurs",
    ),
    Risk(
        "cem",
        "Non-conformité CEM en qualification",
        "Les émissions du calculateur perturbent la liaison radio du porteur.",
        "Règles de routage et pré-essais.",
        0.060,
        "0.35",
        "ING-CARTE",
        "calc-rout",
        "Blindage et reprise du routage",
    ),
    Risk(
        "icd",
        "Interfaces du porteur instables",
        "Le constructeur du drone modifie ses interfaces en cours de développement.",
        "ICD signé à la PDR, évolutions par avenant.",
        0.050,
        "0.25",
        "ARCH-SYS",
        "icd",
        "Reprise de l'ICD et des adaptations",
    ),
    Risk(
        "conn",
        "Retard d'approvisionnement des connecteurs durcis",
        "Le fabricant des connecteurs allonge ses délais.",
        "Commande anticipée et seconde source.",
        0.008,
        "0.40",
        "TECH-PROJ",
        "int-meca",
        "Reprise des torons avec des connecteurs de substitution",
    ),
    Risk(
        "fpga",
        "Compétence FPGA indisponible",
        "La charge d'autres affaires retarde la conception FPGA.",
        "Réservation des ressources au plan de charge.",
        0.030,
        "0.30",
        "ING-FPGA",
        "fpga-conc",
        "Renfort sous assistance technique",
    ),
    Risk(
        "exp",
        "Contrôle à l'exportation d'un composant",
        "Un composant soumis à licence bloque la livraison de série.",
        "Revue de la liste des composants avant la CDR.",
        0.020,
        "0.15",
        "ING-SOUT",
        "compo",
        "Dossier de licence et substitution",
    ),
)
INTERFACE_BOARD = Risk(
    "carte-itf",
    "Mise au point de la carte d'interfaces nouvelle",
    "La carte nouvelle demande une seconde itération de fabrication.",
    "Simulation et revue de schéma.",
    0.040,
    "0.30",
    "ING-CARTE",
    "itf-sch",
    "Seconde itération de la carte d'interfaces",
)
COMPATIBILITY = Risk(
    "compat",
    "Compatibilité de la carte réutilisée",
    "La carte d'un équipement précédent ne tient pas toutes les exigences d'environnement.",
    "Essais anticipés de la carte existante.",
    0.030,
    "0.30",
    "ING-CARTE",
    "itf-adapt",
    "Adaptation complémentaire de la carte réutilisée",
)
# Discovered in the work: the month after the order it is declared in.
DISCOVERED = {
    3: (
        Risk(
            "cyber",
            "Exigences de cybersécurité renforcées",
            "Le client durcit ses exigences de sécurité après l'analyse de menaces.",
            "Analyse de sécurité partagée dès la SRR.",
            0.050,
            "0.40",
            "ING-SSI",
            "ssi-an",
            "Durcissement du démarrage et des échanges",
        ),
        Risk(
            "masse",
            "Dépassement du bilan de masse",
            "La masse de la charge utile réduit l'autonomie du porteur.",
            "Suivi mensuel du bilan de masse.",
            0.060,
            "0.35",
            "ING-MECA",
            "arch-meca",
            "Allègement du boîtier",
        ),
        Risk(
            "liaison",
            "Débit de la liaison de données insuffisant",
            "Le débit réel de la liaison ne permet pas la retransmission des images.",
            "Mesures sur la liaison du porteur.",
            0.030,
            "0.30",
            "DEV",
            "log-liai",
            "Compression embarquée",
        ),
    ),
    8: (
        Risk(
            "banc",
            "Moyens d'essais en retard",
            "L'instrumentation du banc est livrée après la fin de l'intégration.",
            "Location d'un moyen équivalent.",
            0.030,
            "0.30",
            "AUTOM",
            "spec-moy",
            "Essais sur des moyens loués",
        ),
    ),
    11: (
        Risk(
            "integ",
            "Anomalies d'intégration matériel et logiciel",
            "L'intégration révèle des défauts d'interface entre cartes et logiciel.",
            "Intégration progressive sur maquettes.",
            0.040,
            "0.30",
            "DEV",
            "int-log",
            "Campagne de correction d'intégration",
        ),
    ),
}
# The reviews of the risks: month after the order -> (key, probability); nought dismisses.
REVIEWS: dict[int, tuple[tuple[str, str], ...]] = {
    2: (("icd", "0.25"),),
    5: (("icd", "0"), ("liaison", "0"), ("exp", "0"), ("masse", "0.25"), ("perf", "0.30")),
    7: (("obso", "0.25"), ("therm", "0.15"), ("cyber", "0.25"), ("perf", "0.20"), ("cem", "0.25")),
    9: (("masse", "0"), ("compat", "0"), ("vib", "0.20")),
    11: (("fpga", "0"), ("obso", "0.15"), ("cyber", "0.15")),
    13: (("banc", "0"), ("therm", "0.10"), ("integ", "0.20"), ("obso", "0.10")),
    14: (("perf", "0"), ("therm", "0"), ("cyber", "0"), ("cem", "0.20")),
    15: (("vib", "0.20"), ("integ", "0.15"), ("cem", "0.15")),
    17: (("vib", "0"), ("integ", "0"), ("cem", "0")),
    19: (("obso", "0"),),
}
# The month the connectors are late for good.
OCCURRENCE = (11, "conn")
