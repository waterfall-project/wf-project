# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The risks of the helicopter health monitoring system, and what each round of the offer does.

The severity of a risk is its own estimate, sized as a share of the amount of the first offer,
optional tranches included; the probabilities are set so that what is covered, the sum of severity
times probability, is about 15 % of that amount at the first round. The rounds that follow add,
dismiss or lower risks by the hypotheses negotiated: the sensors bought qualified, the trials run
side by side, what the client commits to. No own estimate employs a role of the software service,
whose lines the round in progress empties.
"""

from wftools.demodronerisks import Risk

INITIAL = (
    Risk(
        "seuils",
        "Seuils de détection non convergents",
        "Les signatures vibratoires relevées en vol ne permettent pas de régler des seuils qui "
        "tiennent le taux de fausses alarmes demandé.",
        "Maquette des traitements rejouée sur des enregistrements de vol dès la conception "
        "préliminaire.",
        0.060,
        "0.35",
        "ING-CALC",
        "trr",
        "Campagne de vols complémentaire et reprise des seuils",
    ),
    Risk(
        "dispo",
        "Indisponibilité de l'hélicoptère d'essai",
        "L'appareil prêté par le client est retenu par ses opérations ou sa maintenance pendant "
        "les campagnes de vols.",
        "Créneaux réservés au planning de référence, campagne découpée en périodes courtes.",
        0.050,
        "0.30",
        "ING-IVV",
        "trr",
        "Reprise de la campagne de vols après report",
    ),
    Risk(
        "certif",
        "Exigences de navigabilité de l'installation renforcées",
        "L'autorité demande des démonstrations supplémentaires pour l'installation des capteurs "
        "sur les ensembles tournants.",
        "Échanges anticipés avec l'autorité, dossier de modification soumis avant la CDR.",
        0.055,
        "0.30",
        "ARCH-SYS",
        "cdr",
        "Compléments de justification pour la navigabilité",
    ),
    Risk(
        "obso",
        "Obsolescence d'un composant critique",
        "Un composant du calculateur passe en fin de vie avant la livraison de la série.",
        "Achat de précaution et composant de substitution identifié.",
        0.045,
        "0.30",
        "ING-CARTE",
        "pdr",
        "Reconception autour d'un composant de substitution",
    ),
    Risk(
        "cem",
        "Non-conformité électromagnétique ou à la foudre en qualification",
        "Le calculateur ou ses harnais ne tiennent pas les niveaux d'émission, de susceptibilité "
        "ou de foudre indirecte.",
        "Règles de routage, blindage des harnais et pré-essais des cartes.",
        0.045,
        "0.35",
        "ING-CARTE",
        "cdr",
        "Reprise du filtrage, du blindage et du routage",
    ),
    Risk(
        "vib",
        "Tenue des supports de capteurs aux vibrations",
        "Les supports posés sur les carters se fissurent ou faussent la mesure sous le spectre "
        "de l'hélicoptère.",
        "Calcul vibratoire et essais des supports sur pot vibrant avant la CDR.",
        0.035,
        "0.30",
        "ING-MECA",
        "cdr",
        "Reconception et requalification des supports",
    ),
    Risk(
        "fpga",
        "Ressources du FPGA insuffisantes",
        "Le prétraitement de toutes les voies ne tient pas dans le composant retenu.",
        "Synthèses anticipées et marge de ressources sur le composant.",
        0.035,
        "0.30",
        "ING-FPGA",
        "pdr",
        "Réécriture du prétraitement ou changement de composant",
    ),
    Risk(
        "masse",
        "Dépassement de la masse allouée",
        "Les harnais et les supports dépassent la masse que le constructeur alloue au système.",
        "Bilan de masse tenu à chaque revue.",
        0.030,
        "0.25",
        "ING-MECA",
        "pdr",
        "Allègement des harnais et des supports",
    ),
    Risk(
        "volume",
        "Volume des données de vol sous-estimé",
        "Les enregistrements bruts demandés par les analystes dépassent la mémoire de masse et "
        "allongent le déchargement.",
        "Budget de mémoire au dossier d'architecture, enregistrement brut sur déclenchement.",
        0.040,
        "0.30",
        "ARCH-SYS",
        "pdr",
        "Reprise de l'architecture d'enregistrement et de déchargement",
    ),
)
IN_HOUSE = Risk(
    "capt-interne",
    "Mise au point des capteurs développés en interne",
    "Acme n'a jamais conçu de capteur de particules d'huile : la mise au point peut demander "
    "plusieurs itérations.",
    "Maquette du capteur et mesures précoces sur banc d'huile.",
    0.080,
    "0.40",
    "ING-CARTE",
    "pdr",
    "Seconde itération des capteurs",
)
SUPPLIER = Risk(
    "capt-fourn",
    "Dépendance au fournisseur de capteurs",
    "Capteurs Orvane, seul à adapter et à qualifier les capteurs, prend du retard sur ses revues.",
    "Revues imposées au fournisseur aux mêmes jalons et point mensuel sur place.",
    0.035,
    "0.35",
    "ING-VALID",
    "cdr",
    "Appui d'Acme chez le fournisseur de capteurs",
)
PARALLEL = Risk(
    "parallele",
    "Qualification reprise après les essais en vol",
    "La qualification menée pendant les vols porte sur une définition que les campagnes font "
    "encore évoluer.",
    "Définition figée à la TRR, écarts des vols instruits chaque semaine.",
    0.045,
    "0.35",
    "ING-IVV",
    "trr",
    "Reprise partielle des essais de qualification",
)
WIRELESS = Risk(
    "liaison",
    "Homologation de la liaison de déchargement sans fil",
    "La liaison sans fil demandée au cinquième tour doit être homologuée pour un emploi sur "
    "base ; ses exigences ne sont pas connues.",
    "Exigences demandées au client avant la remise de l'offre.",
    0.030,
    "0.30",
    "ARCH-SYS",
    "cdr",
    "Dossier d'homologation de la liaison sans fil",
)
# What each round after the first declares.
DECLARED: dict[int, tuple[Risk, ...]] = {2: (SUPPLIER,), 3: (PARALLEL,), 5: (WIRELESS,)}
# What each round reviews: (key, probability); nought dismisses.
REVIEWS: dict[int, tuple[tuple[str, str], ...]] = {
    2: (("capt-interne", "0"),),
    3: (("dispo", "0.40"),),
    4: (("seuils", "0.20"), ("certif", "0"), ("dispo", "0.25"), ("masse", "0")),
}
