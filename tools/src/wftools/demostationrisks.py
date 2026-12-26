# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The risks of the communication station and the probabilities each review gives them.

The severity of a risk is its own estimate, sized here as a share of the budget of the firm
tranche; the probabilities are set so that what remains to cover, the sum of severity times
probability, follows the profile of the affair: about 15 % of the budget at the start, 20 % in
preliminary design with the risks it discovers, 10 % in detailed design, under 5 % before the
qualification, then the residual risks of the series and of the support. The dependence on the
radio frequency subcontractor and an integration risk occur; the others are dismissed.
"""

from wftools.demodronerisks import Risk

INITIAL = (
    Risk(
        "obso",
        "Obsolescence d'un composant critique",
        "Un composant du poste passe en fin de vie avant la livraison de la série.",
        "Achat de précaution et composant de substitution identifié.",
        0.056,
        "0.35",
        "ING-CARTE",
        "pdr",
        "Reconception autour d'un composant de substitution",
    ),
    Risk(
        "therm",
        "Échauffement du coffret en soute",
        "Sans ventilation, les cartes dépassent la température admise de leurs composants.",
        "Étude thermique dès la conception préliminaire.",
        0.045,
        "0.30",
        "ING-CALC",
        "boit-therm",
        "Reprise du drain thermique du coffret",
    ),
    Risk(
        "timing",
        "Fermeture temporelle du FPGA",
        "La chaîne de traitement ne tient pas la fréquence d'horloge sur le composant retenu.",
        "Synthèses anticipées et marge de ressources sur le composant.",
        0.062,
        "0.35",
        "ING-FPGA",
        "fpga-spec",
        "Réécriture des chemins critiques du FPGA",
    ),
    Risk(
        "debit",
        "Débit utile de la liaison insuffisant",
        "Le débit réel en roulage ne permet pas le service demandé.",
        "Maquette du protocole et mesures sur véhicule.",
        0.056,
        "0.30",
        "DEV",
        "proto-algo",
        "Adaptation des formes d'onde et du protocole",
    ),
    Risk(
        "cem",
        "Non-conformité électromagnétique en qualification",
        "Le poste perturbe les autres équipements du véhicule ou en est perturbé.",
        "Règles de routage et pré-essais des cartes.",
        0.050,
        "0.35",
        "ING-CARTE",
        "calc-conc-rout",
        "Blindage et reprise du routage",
    ),
    Risk(
        "vib",
        "Tenue aux vibrations et aux chocs",
        "Le profil vibratoire des véhicules à chenilles dégrade la connectique interne.",
        "Calcul vibratoire et amortisseurs de caisse.",
        0.034,
        "0.30",
        "ING-MECA",
        "boit-vib",
        "Renfort des fixations et des connecteurs",
    ),
    Risk(
        "icd",
        "Interfaces du véhicule instables",
        "L'intégrateur fait évoluer les interfaces du véhicule en cours de développement.",
        "ICD signé à la PDR, évolutions par avenant.",
        0.045,
        "0.25",
        "ARCH-SYS",
        "icd",
        "Reprise de l'ICD et des adaptations",
    ),
    Risk(
        "agre",
        "Agrément du chiffrement",
        "L'autorité d'homologation demande une évolution du module de chiffrement.",
        "Échanges anticipés avec l'autorité.",
        0.039,
        "0.25",
        "ING-SSI",
        "ssi-an",
        "Évolution du chiffrement et nouveau dossier",
    ),
    Risk(
        "comp",
        "Compétence FPGA indisponible",
        "La charge d'autres affaires retarde la conception FPGA.",
        "Réservation des ressources au plan de charge.",
        0.028,
        "0.30",
        "ING-FPGA",
        "fpga-spec",
        "Renfort sous assistance technique",
    ),
)
IN_HOUSE = Risk(
    "rf-interne",
    "Mise au point des antennes développées en interne",
    "Acme ne maîtrise pas la conception des antennes : la mise au point peut demander plusieurs "
    "itérations.",
    "Prototypes et mesures précoces en chambre.",
    0.090,
    "0.40",
    "ING-CARTE",
    "pdr",
    "Seconde itération des antennes et de la carte radiofréquence",
)
DEPENDENCE = Risk(
    "rf-retard",
    "Retard du sous-traitant radiofréquence",
    "Le bureau d'études Hertzia Études, seul à concevoir la chaîne radiofréquence et les antennes, "
    "prend du retard sur ses revues.",
    "Revues imposées au fournisseur aux mêmes jalons et point mensuel sur place.",
    0.030,
    "0.40",
    "ING-CARTE",
    "st-rf-cdr",
    "Appui d'Acme chez le sous-traitant radiofréquence",
)
PARALLEL = Risk(
    "fai-qual",
    "Premier article repris après la qualification",
    "La qualification menée en parallèle du premier article révèle un défaut qui l'oblige à être "
    "repris.",
    "Figer la définition à la TRR et suivre de près les essais.",
    0.040,
    "0.30",
    "ING-METH",
    "prr",
    "Reprise du premier article",
)
# Discovered in the work: the month after the order it is declared in.
DISCOVERED: dict[int, tuple[Risk, ...]] = {
    2: (
        Risk(
            "cyber",
            "Exigences de cybersécurité renforcées",
            "L'analyse de menaces du client durcit les exigences de démarrage sécurisé.",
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
            "La masse du coffret et des antennes dépasse l'allocation de l'intégrateur.",
            "Suivi mensuel du bilan de masse.",
            0.055,
            "0.35",
            "ING-MECA",
            "arch-meca",
            "Allègement du coffret",
        ),
    ),
    4: (
        Risk(
            "export",
            "Contrôle à l'exportation d'un composant",
            "Un composant soumis à licence bloque la livraison de la série.",
            "Revue de la liste des composants avant la CDR.",
            0.030,
            "0.30",
            "ING-SOUT",
            "compo",
            "Dossier de licence et substitution",
        ),
    ),
    6: (
        Risk(
            "integ",
            "Anomalies d'intégration radiofréquence",
            "L'intégration des antennes du sous-traitant révèle des défauts d'interface.",
            "Intégration progressive sur maquettes.",
            0.035,
            "0.40",
            "ING-IVV",
            "int-log",
            "Campagne de correction d'intégration",
        ),
    ),
    7: (
        Risk(
            "cadence",
            "Cadence de la série non tenue",
            "Le montage des coffrets dépasse les temps des gammes sur les premiers lots.",
            "Suivi des temps dès le premier lot.",
            0.035,
            "0.30",
            "MONT-CABL",
            "prr",
            "Renfort de montage sur la série",
        ),
        Risk(
            "rebut",
            "Rebuts de cartes en série",
            "Un défaut de fabrication impose de refaire une partie des cartes de série.",
            "Contrôle renforcé du premier lot.",
            0.020,
            "0.25",
            "MONT-CABL",
            "lot1-integ",
            "Reprise des cartes rebutées",
        ),
        Risk(
            "soutien",
            "Retours de soutien sous garantie",
            "Les premiers mois de service donnent plus de retours que prévu.",
            "Analyse des pannes et correctifs de série.",
            0.030,
            "0.25",
            "TECH-ESSAI",
            "recette",
            "Traitement des retours sous garantie",
        ),
    ),
}
# The reviews of the risks: month after the order -> (key, probability); nought dismisses.
REVIEWS: dict[int, tuple[tuple[str, str], ...]] = {
    3: (("icd", "0.25"), ("timing", "0.35")),
    4: (("rf-retard", "0.50"),),
    6: (("icd", "0"), ("export", "0"), ("masse", "0"), ("therm", "0.20"), ("cyber", "0.25")),
    7: (("debit", "0.20"), ("timing", "0.30"), ("comp", "0.20")),
    9: (("comp", "0"), ("agre", "0.20"), ("cyber", "0.20"), ("therm", "0.15")),
    11: (("timing", "0"), ("agre", "0"), ("cyber", "0"), ("obso", "0.20")),
    13: (("therm", "0"), ("debit", "0.15"), ("vib", "0.20"), ("obso", "0.15")),
    15: (("debit", "0"), ("cem", "0.20"), ("fai-qual", "0.20")),
    17: (("cem", "0"), ("vib", "0"), ("fai-qual", "0"), ("obso", "0.10")),
    19: (("cadence", "0.20"),),
}
# The month each risk occurs -> its key.
OCCURRENCES = {8: "rf-retard", 13: "integ"}
