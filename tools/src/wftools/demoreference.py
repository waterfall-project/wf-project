# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The reference of Acme Inc., the fictitious company of the demonstration set (``fixtures/demo``).

The files of the categories, the rates, the organisation, the roles, the activities and the accounts
are written whole from the tables below; five files that hold little besides are kept and amended:
their summary, the units of duration, the matrix of the risks.
"""

import json
import unicodedata
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from pathlib import Path

    from wftools.mockstructure import JsonObject

AT = "2026-01-01T09:00:00Z"
AUDIT: JsonObject = {
    "created_at": AT,
    "created_by": {"kind": "platform"},
    "updated_at": AT,
    "updated_by": {"kind": "platform"},
}
YEARS = list(range(2023, 2030))
BASE_YEAR, GROWTH = 2026, Decimal("1.025")
SUMMARY = "Jeu de démonstration, Acme Inc."
# The bounds of the matrix of the risks, set so that the risks of the projects spread over it.
PROBABILITY_BOUNDS = ["0.15", "0.25", "0.35"]
SEVERITY_BOUNDS = ["0.01", "0.03", "0.05"]
KEPT = (
    "access_roles.json",
    "actual_cost_mapping.json",
    "duration_units.json",
    "installation.json",
    "reference_settings.json",
)


def uid(n: int) -> str:
    """Give an identifier of the set."""
    return f"01940000-de00-7000-8000-{n:012d}"


def common() -> JsonObject:
    """Give what every object of the reference bears."""
    return {"is_active": True, "available_commands": [], "audit": AUDIT, "lock_version": 1}


TYPES = [  # clé, code, libellé, genre
    ("MO", "MO", "Main-d'œuvre", "labor"),
    ("ACH", "ACH", "Achats d'équipements", "non_labor"),
    ("MOY", "MOY", "Moyens et outillages", "non_labor"),
    ("ST", "ST", "Sous-traitance", "non_labor"),
    ("FR", "FR", "Frais", "non_labor"),
]
TYPE_ID = {key: uid(1 + i) for i, (key, *_r) in enumerate(TYPES)}
TYPE = {key: (label, kind) for key, _c, label, kind in TYPES}

# code, libellé, nature, code comptable, taux 2026 (défaut, Énergie, Défense)
CATEGORIES = [
    ("MO-CDP", "Chef de projet", "MO", "641010", (115, 118, 135)),
    ("MO-INGC", "Ingénieur confirmé", "MO", "641020", (100, 102, 120)),
    ("MO-ING", "Ingénieur", "MO", "641030", (88, 90, 98)),
    ("MO-TECH", "Technicien", "MO", "641040", (66, 70, 72)),
    ("MO-OPE", "Opérateur", "MO", "641050", (54, 57, 58)),
    ("ACH-COTS", "Équipements sur étagère", "ACH", "607100", None),
    ("ACH-COMP", "Composants électroniques", "ACH", "601100", None),
    ("ACH-PCB", "Cartes et circuits imprimés", "ACH", "601200", None),
    ("ACH-MECA", "Pièces mécaniques", "ACH", "601300", None),
    ("ACH-CABL", "Câbles et connectique", "ACH", "601400", None),
    ("MOY-OUT", "Outillages et moyens d'essais", "MOY", "606300", None),
    ("MOY-LIC", "Licences logicielles", "MOY", "651100", None),
    ("ST-ETU", "Études sous-traitées", "ST", "604100", None),
    ("ST-TRAV", "Travaux sur site", "ST", "611100", None),
    ("ST-QUAL", "Essais de qualification en laboratoire", "ST", "611200", None),
    ("ST-FAB", "Fabrication sous-traitée", "ST", "611300", None),
    ("FR-TRANS", "Transport et logistique", "FR", "624100", None),
    ("FR-DEPL", "Déplacements et missions", "FR", "625100", None),
]
CAT_ID = {code: uid(101 + i) for i, (code, *_r) in enumerate(CATEGORIES)}
CAT_LABEL = {code: label for code, label, *_r in CATEGORIES}


def rate(base: int, year: int) -> str:
    """Give the rate of a year: that of 2026 at 2.5 % a year, to the half euro."""
    value = Decimal(base) * GROWTH ** (year - BASE_YEAR)
    return str(((value * 2).quantize(Decimal(1), ROUND_HALF_UP) / 2).quantize(Decimal("0.01")))


def week(hours: int) -> dict[str, str]:
    """Give the hours of a week of five days of so many hours."""
    days = ["monday", "tuesday", "wednesday", "thursday", "friday"]
    return {**{d: str(hours) for d in days}, "saturday": "0", "sunday": "0"}


CALENDARS = [("STD", "Standard 35 h", 7, True), ("CHA", "Chantier 40 h", 8, False)]
CAL_ID = {key: uid(201 + i) for i, (key, *_r) in enumerate(CALENDARS)}
CAL_LABEL = {key: label for key, label, *_r in CALENDARS}

# --- organisation (un parent avant ses enfants) -------------------------------
NODES = [  # code, libellé, parent
    ("ACME", "Acme Inc.", None),
    ("DG", "Direction générale", "ACME"),
    ("SUP", "Fonctions support", "ACME"),
    ("ACH", "Achats", "SUP"),
    ("QPR", "Qualité projets", "SUP"),
    ("ING", "Direction de l'ingénierie", "ACME"),
    ("SYS", "Systèmes et architectures", "ING"),
    ("MEC", "Mécanique", "ING"),
    ("ELE", "Électronique", "ING"),
    ("LOG", "Logiciel", "ING"),
    ("SLI", "Soutien logistique intégré", "ING"),
    ("IND", "Direction industrielle", "ACME"),
    ("MET", "Méthodes et industrialisation", "IND"),
    ("PRD", "Production", "IND"),
    ("QUA", "Qualité et contrôle", "IND"),
    ("DEP", "Déploiement et services", "IND"),
    ("BLE", "Business line Énergie", "ACME"),
    ("BLD", "Business line Défense et Aéronautique", "ACME"),
]
NODE_ID = {code: uid(301 + i) for i, (code, *_r) in enumerate(NODES)}
NODE = {code: (label, parent) for code, label, parent in NODES}


def level(code: str) -> int:
    """Give the depth of a node, one for the root."""
    parent = NODE[code][1]
    return 1 if parent is None else 1 + level(parent)


# --- rôles de ressources : code, libellé, nœud, catégorie, effectif, calendrier
ROLES = [
    ("ARCH-SYS", "Architecte système", "SYS", "MO-INGC", 4, "STD"),
    ("ING-EXI", "Ingénieur exigences", "SYS", "MO-ING", 5, "STD"),
    ("ING-IVV", "Ingénieur intégration et validation", "SYS", "MO-ING", 3, "STD"),
    ("ING-CALC", "Ingénieur calcul", "MEC", "MO-INGC", 5, "STD"),
    ("ING-MECA", "Ingénieur conception mécanique", "MEC", "MO-ING", 8, "STD"),
    ("TECH-PROJ", "Technicien projeteur", "MEC", "MO-TECH", 9, "STD"),
    ("ING-CARTE", "Ingénieur conception de cartes", "ELE", "MO-ING", 10, "STD"),
    ("ING-FPGA", "Ingénieur FPGA", "ELE", "MO-INGC", 7, "STD"),
    ("TECH-CAO", "Technicien CAO et routage", "ELE", "MO-TECH", 6, "STD"),
    ("ING-VALID", "Ingénieur validation électronique", "ELE", "MO-ING", 7, "STD"),
    ("ARCH-LOG", "Architecte logiciel", "LOG", "MO-INGC", 4, "STD"),
    ("DEV", "Développeur", "LOG", "MO-ING", 20, "STD"),
    ("DEVOPS", "Ingénieur DevOps", "LOG", "MO-ING", 4, "STD"),
    ("ING-SSI", "Ingénieur sécurité des systèmes d'information", "LOG", "MO-INGC", 3, "STD"),
    ("AUTOM", "Automaticien", "LOG", "MO-ING", 7, "STD"),
    ("ING-SDF", "Ingénieur sûreté de fonctionnement", "SLI", "MO-INGC", 5, "STD"),
    ("ING-SOUT", "Ingénieur soutien et documentation", "SLI", "MO-ING", 5, "STD"),
    ("ING-METH", "Ingénieur méthodes", "MET", "MO-ING", 4, "STD"),
    ("TECH-INDUS", "Technicien d'industrialisation", "MET", "MO-TECH", 6, "STD"),
    ("MONT-CABL", "Monteur câbleur", "PRD", "MO-OPE", 30, "STD"),
    ("TECH-ESSAI", "Technicien d'essais usine", "PRD", "MO-TECH", 12, "STD"),
    ("ORDO", "Responsable d'ordonnancement", "PRD", "MO-TECH", 5, "STD"),
    ("CTRL-ENT", "Contrôleur d'entrée", "QUA", "MO-OPE", 7, "STD"),
    ("ING-QPROD", "Ingénieur qualité production", "QUA", "MO-ING", 8, "STD"),
    ("CHEF-CHANT", "Chef de chantier", "DEP", "MO-ING", 8, "CHA"),
    ("TECH-INST", "Technicien d'installation", "DEP", "MO-TECH", 22, "CHA"),
    ("MES", "Metteur en service", "DEP", "MO-TECH", 12, "CHA"),
    ("TECH-MAINT", "Technicien de maintenance", "DEP", "MO-TECH", 8, "CHA"),
    ("ACHETEUR", "Acheteur", "ACH", "MO-ING", 5, "STD"),
    ("ING-QPROJ", "Ingénieur qualité projet", "QPR", "MO-INGC", 4, "STD"),
    ("CDP-EN", "Chef de projet Énergie", "BLE", "MO-CDP", 6, "STD"),
    ("IA-EN", "Ingénieur d'affaires Énergie", "BLE", "MO-INGC", 6, "STD"),
    ("CDP-DA", "Chef de projet Défense et Aéronautique", "BLD", "MO-CDP", 8, "STD"),
    ("IA-DA", "Ingénieur d'affaires Défense et Aéronautique", "BLD", "MO-INGC", 8, "STD"),
]

# --- comptes : nom, prénom, nœud, rôles d'habilitation -------------------------
ACCOUNTS = [
    ("Besson", "Claire", "BLD", ["project_manager"]),
    ("Lacroix", "Mathieu", "BLD", ["project_manager"]),
    ("Garnier", "Sophie", "BLE", ["project_manager"]),
    ("Fontaine", "Isabelle", "BLD", ["manager"]),
    ("Dubois", "Laurent", "BLE", ["manager"]),
    ("Marchand", "Hélène", "ING", ["manager"]),
    ("Renaud", "Philippe", "IND", ["manager"]),
    ("Benali", "Karim", "LOG", ["manager"]),
    ("Démonstration", "Visiteur", "DG", ["visitor"]),
]
EMAIL = {"Démonstration": "visiteur@acme.example"}


def _plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if c.isascii() and c.isalnum())


def _written() -> dict[str, tuple[str, object]]:
    """Give each file written whole: its summary and its value."""
    found: dict[str, tuple[str, object]] = {}

    def write(name: str, summary: str, value: object) -> None:
        found[name] = (summary, value)

    write(
        "cost_types.json",
        "les natures de coût.",
        {
            "items": [
                {
                    "cost_type_id": TYPE_ID[key],
                    "code": code,
                    "label": label,
                    "kind": kind,
                    **common(),
                }
                for key, code, label, kind in TYPES
            ]
        },
    )
    write(
        "volume/cost_categories.json",
        "les catégories de coût : cinq de main-d'œuvre, treize segments d'achats.",
        {
            "items": [
                {
                    "cost_category_id": CAT_ID[code],
                    "code": code,
                    "label": label,
                    "cost_type_id": TYPE_ID[nature],
                    "cost_type_label": TYPE[nature][0],
                    "cost_type_kind": TYPE[nature][1],
                    "cost_type_is_active": True,
                    "accounting_code": accounting,
                    **common(),
                }
                for code, label, nature, accounting, _rates in CATEGORIES
            ]
        },
    )
    labour = [(code, label, rates) for code, label, _n, _a, rates in CATEGORIES if rates]
    write(
        "volume/hourly_rate_grid.json",
        "les taux horaires par défaut, de 2023 à 2029.",
        {
            "years": YEARS,
            "rows": [
                {
                    "cost_category_id": CAT_ID[code],
                    "code": code,
                    "label": label,
                    "is_active": True,
                    "cells": [
                        {
                            "cost_category_id": CAT_ID[code],
                            "year": year,
                            "amount": rate(rates[0], year),
                            "audit": AUDIT,
                            "lock_version": 1,
                        }
                        for year in YEARS
                    ],
                }
                for code, label, rates in labour
            ],
            "meta": {"limit": 500, "offset": 0, "total": len(labour)},
        },
    )
    write(
        "activities.json",
        "les deux activités et leurs grilles de taux propres, complètes "
        "(WF-REF-0200, WF-REF-0210).",
        {
            "activities": [
                {
                    "activity_id": uid(71 + rank),
                    "code": code,
                    "label": label,
                    "own_rates": [
                        {
                            "cost_category_id": CAT_ID[cat],
                            "amounts": {str(y): rate(rates[1 + rank], y) for y in YEARS},
                        }
                        for cat, _l, rates in labour
                    ],
                }
                for rank, (code, label) in enumerate(
                    [("EN", "Énergie"), ("DA", "Défense et Aéronautique")]
                )
            ]
        },
    )
    write(
        "calendars_with_inactive.json",
        "les calendriers.",
        {
            "items": [
                {
                    "calendar_id": CAL_ID[key],
                    "label": label,
                    "weekly_hours": week(hours),
                    "is_default": default,
                    **common(),
                }
                for key, label, hours, default in CALENDARS
            ]
        },
    )
    write(
        "org_nodes_with_inactive.json",
        "l'organisation, un parent avant ses enfants.",
        [
            {
                "org_node_id": NODE_ID[code],
                "code": code,
                "label": label,
                "parent_id": None if parent is None else NODE_ID[parent],
                "parent_label": None if parent is None else NODE[parent][0],
                "level": level(code),
                **common(),
            }
            for code, label, parent in NODES
        ],
    )
    write(
        "resource_roles.json",
        "les rôles de ressources, par service.",
        {
            "items": [
                {
                    "resource_role_id": uid(401 + i),
                    "code": code,
                    "label": label,
                    "org_node_id": NODE_ID[node],
                    "org_node_label": NODE[node][0],
                    "cost_category_id": CAT_ID[cat],
                    "cost_category_label": CAT_LABEL[cat],
                    "calendar_id": CAL_ID[cal],
                    "calendar_label": CAL_LABEL[cal],
                    "capacity": {"monthly_hours": "0.00", "headcount": str(head)},
                    **common(),
                }
                for i, (code, label, node, cat, head, cal) in enumerate(ROLES)
            ],
            "meta": {"limit": 500, "offset": 0, "total": len(ROLES)},
        },
    )
    write(
        "accounts.json",
        "les comptes : chefs de projet, managers et le visiteur ; noms fictifs.",
        {
            "accounts": [
                {
                    "user_id": uid(601 + i),
                    "last_name": last,
                    "first_name": first,
                    "email": EMAIL.get(last, f"{_plain(first)}.{_plain(last)}@acme.example"),
                    "org_node_id": NODE_ID[node],
                    "access_roles": roles,
                }
                for i, (last, first, node, roles) in enumerate(ACCOUNTS)
            ]
        },
    )
    return found


def _dumped(document: object) -> str:
    return json.dumps(document, ensure_ascii=False, indent=2) + "\n"


def _amended(name: str, text: str) -> str:
    document = cast("JsonObject", json.loads(text))
    summary = cast("str", document["summary"])
    document["summary"] = summary.replace(
        "BOUCHON à remplacer (jeu de démonstration, Acme Inc.)", SUMMARY
    )
    value = cast("JsonObject", document["value"])
    if name == "duration_units.json":
        value |= {"hours_per_day": "7", "hours_per_week": "35", "days_per_month": "20"}
    if name == "reference_settings.json":
        matrix = cast("JsonObject", value["risk_matrix"])
        matrix["probability_bounds"] = list(PROBABILITY_BOUNDS)
        matrix["severity_bounds"] = list(SEVERITY_BOUNDS)
    return _dumped(document)


def files(directory: Path) -> dict[str, str]:
    """Give the files of the reference of the set, by their path under it."""
    found = {
        name: _dumped({"summary": f"{SUMMARY} — {summary}", "value": value})
        for name, (summary, value) in _written().items()
    }
    found |= {name: _amended(name, (directory / name).read_text(encoding="utf-8")) for name in KEPT}
    return found
