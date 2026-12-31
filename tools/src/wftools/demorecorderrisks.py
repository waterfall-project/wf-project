# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The risks of the flight recorder and the probabilities each review gives them.

The severity of a risk is its own estimate, sized here as a share of the budget of the firm
tranche of the reference, as the station's: the optional tranches, which nobody has affirmed, do
not size it. The probabilities are set so that what remains to cover, the sum of severity times
probability, follows the profile of the affair: about 15 % of that budget at the start, 20 % in
preliminary design with the risks it discovers, 10 % in detailed design, then less as the
development goes.
The obsolescence of the memory occurs in detailed design; then the fire test of the mock-up of the
capsule fails, and the risk everybody feared occurs. The others are dismissed one after another.
"""

from wftools.demodronerisks import Risk

INITIAL = (
    Risk(
        "feu",
        "Échec de l'essai de tenue au feu de la capsule",
        "La mémoire dépasse sa température admise pendant l'heure de flamme à 1 100 °C : les "
        "données ne sont plus relues, la protection thermique est à reprendre.",
        "Essais d'isolants sur éprouvettes dès la conception préliminaire, essai de "
        "développement sur maquette avant de figer la définition.",
        0.040,
        "0.35",
        "ING-CALC",
        "caps-ess-dep",
        "Reprise de la protection thermique de la capsule",
    ),
    Risk(
        "choc",
        "Tenue de la capsule au choc et à la pénétration",
        "Le blindage se déforme au choc de 3 400 g ou à la pénétration, et le module mémoire "
        "est endommagé.",
        "Calculs dès la conception préliminaire, essai de choc de développement sur maquette.",
        0.035,
        "0.30",
        "ING-MECA",
        "caps-choc",
        "Renfort du blindage et des fixations du module mémoire",
    ),
    Risk(
        "obso",
        "Obsolescence de la mémoire qualifiée",
        "Le fabricant arrête la mémoire retenue avant la série : la carte mémoire est à "
        "reprendre autour d'un autre composant.",
        "Veille auprès du fabricant, composant de substitution identifié.",
        0.040,
        "0.35",
        "ING-CARTE",
        "trait-just",
        "Reconception de la carte mémoire autour d'un composant de substitution",
    ),
    Risk(
        "regl",
        "Évolution de la réglementation en cours de développement",
        "L'autorité allonge la durée d'enregistrement ou ajoute des paramètres obligatoires.",
        "Veille réglementaire, marge de capacité de la mémoire, évolutions par avenant.",
        0.040,
        "0.30",
        "ING-EXI",
        "stb",
        "Reprise des exigences et de la capacité d'enregistrement",
    ),
    Risk(
        "logc",
        "Preuves du logiciel plus lourdes que chiffré",
        "Le niveau d'assurance demandé impose une couverture structurelle et des revues "
        "indépendantes au-delà du chiffrage.",
        "Plan d'assurance du logiciel accepté par le client dès la PDR.",
        0.045,
        "0.30",
        "DEV",
        "log-arch",
        "Compléments de vérification du logiciel",
    ),
    Risk(
        "cem",
        "Non-conformité électromagnétique ou à la foudre en qualification",
        "L'enregistreur perturbe les équipements de l'avion, ou ne tient pas les effets "
        "indirects de la foudre.",
        "Règles de routage et pré-essais des cartes.",
        0.035,
        "0.30",
        "ING-CARTE",
        "trait-conc-rout",
        "Blindage, protections et reprise du routage",
    ),
    Risk(
        "vib",
        "Tenue aux vibrations de l'avion",
        "Le profil vibratoire de la soute dégrade la connectique interne.",
        "Calcul vibratoire et choix de connecteurs verrouillés.",
        0.025,
        "0.30",
        "ING-MECA",
        "boit-vib",
        "Renfort des fixations et des connecteurs",
    ),
    Risk(
        "icd",
        "Interfaces de l'avion instables",
        "L'avionneur fait évoluer les bus et les paramètres en cours de développement.",
        "ICD signé à la PDR, évolutions par avenant.",
        0.035,
        "0.30",
        "ARCH-SYS",
        "icd",
        "Reprise de l'ICD et des trames d'enregistrement",
    ),
    Risk(
        "ener",
        "Autonomie de la réserve d'énergie insuffisante",
        "Les supercondensateurs ne tiennent pas l'autonomie demandée après la coupure du "
        "réseau de bord, à froid.",
        "Étude dès la conception préliminaire, marge de capacité.",
        0.030,
        "0.30",
        "ING-CARTE",
        "et-ener",
        "Reprise de la réserve d'énergie",
    ),
    Risk(
        "comp",
        "Compétence FPGA indisponible",
        "La charge d'autres affaires retarde la conception FPGA.",
        "Réservation des ressources au plan de charge.",
        0.025,
        "0.25",
        "ING-FPGA",
        "fpga-spec",
        "Renfort sous assistance technique",
    ),
    Risk(
        "audio",
        "Qualité audio insuffisante après compression",
        "L'intelligibilité des voies de l'équipage ne tient pas l'exigence après compression.",
        "Maquette de la compression sur des enregistrements réels.",
        0.030,
        "0.30",
        "DEV",
        "maq-comp",
        "Changement d'algorithme de compression",
    ),
)
# What the fire risk asks of a second role, as a part of its severity.
SECOND_ROLE = {"feu": ("ING-MECA", 0.4)}
# The working days of the own estimate of a risk, a month unless said here.
DAYS = {"feu": 30}

IN_HOUSE = Risk(
    "moyens",
    "Mise au point des moyens d'essais de survie à l'accident",
    "Acme n'a jamais réalisé de four d'essai au feu ni de banc de choc : leur mise au point "
    "peut demander plusieurs itérations.",
    "Visite d'un laboratoire équipé, étalonnage précoce.",
    0.060,
    "0.40",
    "ING-IVV",
    "pdr",
    "Seconde itération des moyens d'essais de survie à l'accident",
)
LABORATORY = Risk(
    "labo",
    "Indisponibilité du laboratoire d'essais",
    "Le Laboratoire Essais Montbrun, seul à faire les essais de feu et de choc, n'a pas de "
    "créneau à la date demandée.",
    "Créneaux réservés au contrat, point trimestriel avec le laboratoire.",
    0.025,
    "0.35",
    "ING-IVV",
    "st-q-cdr",
    "Replanification des essais et campagne décalée",
)
REUSE = Risk(
    "reprise",
    "Carte d'acquisition réutilisée incompatible",
    "La carte de la génération précédente ne tient pas les bus et les cadences du nouvel avion.",
    "Essais de la carte existante dès la conception préliminaire.",
    0.030,
    "0.30",
    "ING-CARTE",
    "acq-adapt",
    "Reprise de la carte d'acquisition",
)
FORWARD = (
    Risk(
        "anticip",
        "Mémoires commandées avant la CDR à reprendre",
        "La définition évolue entre la PDR et la CDR, et les mémoires commandées à la PDR ne "
        "conviennent plus.",
        "Commande limitée aux prototypes, clause de reprise chez le fournisseur.",
        0.025,
        "0.30",
        "ING-CARTE",
        "liv-mem",
        "Reprise des cartes autour des mémoires livrées",
    ),
    Risk(
        "fai-qual",
        "Premier article repris après la qualification",
        "La qualification menée en parallèle du premier article révèle un défaut qui l'oblige "
        "à être repris.",
        "Figer la définition à la TRR et suivre de près les essais.",
        0.025,
        "0.25",
        "ING-METH",
        "prr",
        "Reprise du premier article",
    ),
)
PROTOTYPES = Risk(
    "proto",
    "Prototype indisponible pendant les essais",
    "Avec deux prototypes au lieu de trois, une panne arrête la validation ou la qualification.",
    "Lot de cartes de rechange, partage des prototypes planifié.",
    0.020,
    "0.30",
    "ING-IVV",
    "int-meca",
    "Remise en état d'un prototype et essais décalés",
)
# Discovered in the work: the month after the order it is declared in.
DISCOVERED: dict[int, tuple[Risk, ...]] = {
    3: (
        Risk(
            "cyber",
            "Exigences de protection des enregistrements renforcées",
            "L'analyse de sécurité du client durcit le contrôle d'accès aux enregistrements "
            "et leur effacement.",
            "Analyse de sécurité partagée dès la SRR.",
            0.035,
            "0.40",
            "ING-SSI",
            "ssi-an",
            "Durcissement de l'accès aux enregistrements",
        ),
        Risk(
            "masse",
            "Dépassement du bilan de masse",
            "La masse du blindage et de l'isolant dépasse l'allocation de l'avionneur.",
            "Suivi mensuel du bilan de masse.",
            0.035,
            "0.35",
            "ING-MECA",
            "arch-meca",
            "Allègement du blindage et du boîtier",
        ),
    ),
    8: (
        Risk(
            "dlk",
            "Format des messages de la liaison de données non figé",
            "Le format des messages à enregistrer évolue chez l'avionneur après l'avenant.",
            "ICD de la liaison de données signé à la PDR.",
            0.030,
            "0.40",
            "DEV",
            "spec-dlk",
            "Reprise du décodage des messages",
        ),
    ),
    9: (
        Risk(
            "isol",
            "Source unique de l'isolant haute température",
            "L'isolant retenu n'a qu'un fabricant, dont le délai et la tenue des lots varient.",
            "Lot de précaution, second isolant essayé sur éprouvettes.",
            0.030,
            "0.35",
            "ING-MECA",
            "caps-plans",
            "Qualification d'un second isolant",
        ),
    ),
    21: (
        Risk(
            "feu2",
            "Second échec de l'essai de tenue au feu",
            "La protection thermique reprise ne suffit pas, et la seconde maquette échoue à "
            "son tour.",
            "Calcul recalé sur les mesures du premier essai, marge de 20 °C sur la mémoire.",
            0.035,
            "0.40",
            "ING-CALC",
            "rep-feu-dep",
            "Troisième itération de la protection thermique",
        ),
    ),
    22: (
        Risk(
            "masse2",
            "Masse de la protection thermique renforcée",
            "L'isolant renforcé et la coque reprise font dépasser l'allocation de masse de "
            "l'enregistreur.",
            "Bilan de masse refait à la revue de la seconde maquette.",
            0.030,
            "0.40",
            "ING-MECA",
            "rep-feu-fab",
            "Allègement du boîtier et du plateau de fixation",
        ),
    ),
}
# The reviews of the risks: month after the order -> (key, probability); nought dismisses.
REVIEWS: dict[int, tuple[tuple[str, str], ...]] = {
    7: (("feu", "0.45"),),
    10: (("icd", "0"), ("regl", "0.25")),
    12: (
        ("masse", "0"),
        ("comp", "0"),
        ("audio", "0"),
        ("ener", "0.20"),
        ("cyber", "0.25"),
        ("dlk", "0.25"),
    ),
    13: (("reprise", "0"), ("choc", "0.20"), ("logc", "0.25"), ("isol", "0.25")),
    14: (("cyber", "0"), ("dlk", "0"), ("labo", "0.20")),
    16: (("ener", "0"), ("vib", "0.20")),
    18: (("anticip", "0.15"),),
    19: (("feu", "0.50"),),
    21: (("labo", "0.35"),),
    25: (("feu2", "0"), ("isol", "0"), ("labo", "0.20")),
    26: (("choc", "0"), ("masse2", "0.25")),
}
# The month each risk occurs -> its key.
OCCURRENCES = {15: "obso", 21: "feu"}
