# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The drone payload computer: the plan of the offer, its purchases and its subcontracts.

The plan is ``demodroneplan.txt``; the steering of each month, the purchases and the subcontracts
are built here, each by the rule of its kind. A purchase is a milestone of order and one of
delivery, the time the supplier confirms between them, its line on the delivery. A subcontract is
a specification, a consultation and the milestones of the supplier, which bear its amount.
"""

from pathlib import Path

from wftools import demoreference
from wftools.demoplan import MONTH, WEEK, Item, Line, Plan, links

PLAN = Path(__file__).with_name("demodroneplan.txt")
# The year whose rates estimate the budget the risks are sized against.
RATE_YEAR = 2025
ACTIVITY = 1
MONTHS_OF_WORK = 21

SUBPROJECTS = (
    ("SYS", "Systèmes et architectures"),
    ("ELE", "Électronique"),
    ("LOG", "Logiciel"),
    ("MEC", "Mécanique"),
    ("SLI", "Soutien logistique intégré"),
    ("MET", "Méthodes et industrialisation"),
    ("PRD", "Production"),
    ("QPR", "Qualité projets"),
)
# The subproject of the service each role belongs to; the business line has none.
SERVICES = {
    "SYS": "SYS",
    "MEC": "MEC",
    "ELE": "ELE",
    "LOG": "LOG",
    "SLI": "SLI",
    "MET": "MET",
    "PRD": "PRD",
    "QUA": "PRD",
    "QPR": "QPR",
}

ROLE_LABELS = {code: label for code, label, *_ in demoreference.ROLES}
ROLE_SUBPROJECT = {code: SERVICES.get(node) for code, _label, node, *_ in demoreference.ROLES}

PACKAGES = (
    ("lot-mgt", "Management de projet"),
    ("lot-cp", "Conception préliminaire"),
    ("lot-cd", "Conception détaillée"),
    ("lot-dev", "Développement"),
    ("lot-ivvq", "Intégration, vérification, validation et qualification"),
    ("lot-serie", "Premier de série et production"),
    ("lot-clot", "Recette et clôture"),
)
# The order item of each review: its work package, its label, what it hands over.
ORDER_ITEMS = (
    (
        "liv-kom",
        "lot-mgt",
        "Livrables du KOM",
        (
            "Plan de management",
            "Plan de développement",
            "Plan d'assurance qualité",
            "Plan de gestion de configuration",
            "Plan de gestion des risques",
            "Planning de référence",
        ),
    ),
    (
        "liv-srr",
        "lot-cp",
        "Livrables de la SRR",
        (
            "STB consolidée",
            "Matrice de conformité",
            "Plan d'ingénierie système",
            "Plan de sûreté de fonctionnement",
            "Plan de SSI",
            "Plan de soutien",
        ),
    ),
    (
        "liv-pdr",
        "lot-cp",
        "Livrables de la PDR",
        (
            "Dossier d'architecture système",
            "Spécifications des sous-ensembles",
            "ICD",
            "Dossier de justification préliminaire",
            "APR",
            "Plan de V&V",
            "Plan de qualification",
        ),
    ),
    (
        "liv-cdr",
        "lot-cd",
        "Livrables de la CDR",
        (
            "Dossier de définition",
            "Dossier de conception logicielle",
            "DJD",
            "AMDEC",
            "Procédures d'essais",
            "Spécification des moyens d'essais",
            "Dossier de fabrication du prototype",
        ),
    ),
    (
        "liv-trr",
        "lot-dev",
        "Livrables de la TRR",
        (
            "Prototype",
            "Version logicielle et sa fiche",
            "Rapports de tests logiciels",
            "Moyens d'essais recettés",
            "État de configuration",
        ),
    ),
    (
        "liv-qr",
        "lot-ivvq",
        "Livrables de la QR",
        (
            "Rapports d'essais",
            "Rapports de qualification environnementale",
            "Matrice de conformité finale",
            "Dossier de qualification",
            "Dossier de sécurité",
        ),
    ),
    (
        "liv-prr",
        "lot-serie",
        "Livrables de la PRR/FAI",
        (
            "Dossier de fabrication et de contrôle",
            "Dossier d'industrialisation",
            "Rapport FAI",
            "Procédure de recette usine",
        ),
    ),
    (
        "liv-rec",
        "lot-clot",
        "Livrables de la recette",
        (
            "PV de recette",
            "Documentation utilisateur",
            "Documentation de maintenance",
            "Liste des rechanges",
            "Dossier de clôture",
        ),
    ),
)

# key, label, category, unit price, quantity, weeks of the supplier, what the order follows.
PURCHASES = (
    ("lic", "licences des outils de développement", "MOY-LIC", 22000, 1, 4, "p-dev"),
    ("cots", "modules de calcul sur étagère (prototypes)", "ACH-COTS", 11000, 3, 10, "compo"),
    (
        "comp",
        "composants électroniques des prototypes",
        "ACH-COMP",
        21500,
        3,
        14,
        "calc-sch alim-sch",
    ),
    ("moy", "instrumentation du banc d'essais", "MOY-OUT", 58000, 1, 12, "spec-moy"),
    (
        "pcb",
        "circuits imprimés des prototypes",
        "ACH-PCB",
        4200,
        3,
        8,
        "calc-rout alim-rout itf-rout",
    ),
    ("meca", "pièces mécaniques du prototype", "ACH-MECA", 6000, 3, 10, "boit-plans"),
    ("cabl", "connectique et câbles des prototypes", "ACH-CABL", 2200, 3, 8, "harn"),
    ("serie-cots", "modules de calcul sur étagère (série)", "ACH-COTS", 10200, 25, 16, "cdr"),
    ("serie-comp", "composants électroniques de série", "ACH-COMP", 8600, 25, 18, "cdr"),
    ("serie-pcb", "circuits imprimés de série", "ACH-PCB", 1400, 25, 10, "cdr"),
    ("serie-cabl", "connectique et câbles de série", "ACH-CABL", 700, 25, 10, "cdr"),
)

# The subcontracts: key, supplier, what is ordered, category, amount, the spec follows, the role
# that specifies, and the predecessors of the milestones PDR, CDR and acceptance.
SUBCONTRACTS = (
    (
        "st-q",
        "Laboratoire Essais Montbrun",
        "des essais de qualification environnementale (CEM, climatique, vibrations)",
        "ST-QUAL",
        92000,
        "p-qual",
        "ING-IVV",
        "pdr",
        "cdr",
        "suivi-cem suivi-clim suivi-vib",
    ),
    (
        "st-m",
        "Usinage Ravel et Fils",
        "de la fabrication des 25 boîtiers de série",
        "ST-FAB",
        96000,
        "boit-plans",
        "ING-MECA",
        "cdr",
        "int-meca",
        "st-m-cdr+60",
    ),
)
SHARES = (("sig", 20), ("pdr", 25), ("cdr", 25), ("rec", 30))
STAGES = {
    "sig": "Contractualisation",
    "pdr": "PDR fournisseur",
    "cdr": "CDR fournisseur",
    "rec": "Recette fournisseur",
}

# The deliverables of the plan before the reviews that carry its milestones on the timeline.
MILESTONES_OF_REVIEW = ("kom", "srr", "pdr", "cdr", "trr", "qr", "prr", "recette")


def labour(spec: str) -> tuple[Line, ...]:
    """Read the labour lines of a task, ``role:hours,role:hours``."""
    found: list[Line] = []
    for rank, each in enumerate(spec.split(","), start=1):
        role, _, hours = each.partition(":")
        found.append(
            Line(
                f"l{rank}",
                ROLE_LABELS[role],
                role=role,
                hours=int(hours),
                subproject=ROLE_SUBPROJECT[role],
            )
        )
    return tuple(found)


def parse(text: str) -> Plan:
    """Read the plan."""
    plan = Plan()
    current, top = None, None
    for read in text.splitlines():
        row = read.strip()
        if not row or row.startswith("#"):
            continue
        fields = [each.strip() for each in row.split("|")]
        if row.startswith("@"):
            key = fields[0].removeprefix("@").strip()
            held = fields[2]
            # A summary at the top represents a work package.
            parent = held if held in plan.items else None
            package = None if parent else held
            plan.add(Item(key, fields[1], parent=parent, summary=True, package=package))
            current, top = key, top if parent else key
        elif row.startswith(">"):
            key = fields[0].removeprefix(">").strip()
            after = tuple((name, 0) for name in plan.items if _feeds(plan, name, key))
            # A milestone of review bears its order item, under the task of its work package.
            plan.add(
                Item(
                    key,
                    fields[1],
                    parent=top,
                    milestone=True,
                    produces=(fields[3][:1].upper() + fields[3][1:],),
                    after=after,
                    order_item=fields[2],
                    timeline=True,
                )
            )
        else:
            named, roles, label, scope, produced, after = fields
            key, _, days = named.partition("~")
            plan.add(
                Item(
                    key,
                    label,
                    parent=current,
                    scope=scope,
                    produces=tuple(produced.split(";")),
                    after=links(after),
                    lines=labour(roles),
                    days=int(days) if days else MONTH,
                )
            )
    return plan


def _feeds(plan: Plan, name: str, review: str) -> bool:
    """Tell whether a task of the plan closes on a review: it has no successor in its phase."""
    item = plan.items[name]
    if item.summary or item.milestone:
        return False
    package = {
        "kom": (),
        "srr": ("besoin", "stb", "mconf", "p-is", "p-sdf", "p-ssi", "p-sout"),
        "pdr": (
            "just-prel",
            "apr",
            "p-qual",
            "ssi-an",
            "env-log",
            "proto-algo",
            "ind-prel",
            "compo",
            "et-therm",
            "et-vib",
        ),
        "cdr": ("djd", "proc-ess", "spec-moy", "dfab-proto", "fiab", "banc-log"),
        "trr": ("etat-conf", "rap-log", "outil-mont"),
        "qr": ("dos-qual", "dos-sec"),
        "prr": ("dos-fab", "proc-rec"),
        "recette": ("dos-clot", "doc-maint"),
    }
    return name in package[review]


def _steering(plan: Plan) -> None:
    plan.add(Item("pil", "Pilotage du projet", parent="mgt", summary=True))
    plan.add(Item("qual", "Assurance qualité du projet", parent="mgt", summary=True))
    previous = "kom"
    quality = "kom"
    for month in range(1, MONTHS_OF_WORK + 1):
        key = f"pil-{month:02d}"
        plan.add(
            Item(
                key,
                f"Pilotage — mois {month}",
                parent="pil",
                scope="tenue du planning et des coûts, revue mensuelle, relation client",
                produces=(f"Rapport d'avancement du mois {month}",),
                after=((previous, 0),),
                lines=labour("CDP-DA:60,IA-DA:8"),
            )
        )
        previous = key
        key = f"aq-{month:02d}"
        plan.add(
            Item(
                key,
                f"Suivi qualité — mois {month}",
                parent="qual",
                scope="audits, traitement des écarts, suivi des fournisseurs",
                produces=(f"Bilan qualité du mois {month}",),
                after=((quality, 0),),
                lines=labour("ING-QPROJ:30"),
            )
        )
        quality = key


def _purchases(plan: Plan) -> None:
    plan.add(Item("appro", "Approvisionnements", summary=True))
    for key, label, category, price, quantity, weeks, follows in PURCHASES:
        order = f"cmd-{key}"
        plan.add(
            Item(
                order,
                f"Commande de {label}",
                parent="appro",
                milestone=True,
                after=links(follows),
                note=f"AR reçu le {{fin}} — délai {weeks} semaines.",
                produces=(f"Commande passée ({label})",),
            )
        )
        plan.add(
            Item(
                f"liv-{key}",
                f"Livraison de {label}",
                parent="appro",
                milestone=True,
                after=((order, weeks * WEEK),),
                produces=(f"Réception : {label}",),
                lines=(
                    Line(
                        "l1",
                        label.capitalize(),
                        category=category,
                        amount=price,
                        quantity=quantity,
                        delay=60,
                        engaged_by=order,
                        subproject="MEC" if category == "ACH-MECA" else "ELE",
                    ),
                ),
            )
        )


def _subcontracts(plan: Plan) -> None:
    plan.add(Item("st", "Sous-traitance", summary=True))
    for key, supplier, what, category, amount, follows, role, pdr, cdr, accept in SUBCONTRACTS:
        group = key
        plan.add(Item(group, f"{supplier} : sous-traitance {what}", parent="st", summary=True))
        plan.add(
            Item(
                f"{key}-spec",
                f"Spécification pour le fournisseur — {supplier}",
                parent=group,
                scope=f"cahier des charges {what}",
                produces=(f"Cahier des charges {key}",),
                after=links(follows),
                lines=labour(f"{role}:60"),
            )
        )
        plan.add(
            Item(
                f"{key}-cons",
                f"Consultation — {supplier}",
                parent=group,
                scope="consultation, comparaison des offres et choix",
                produces=("Dossier de choix du fournisseur",),
                after=((f"{key}-spec", 0),),
                days=2 * WEEK,
                lines=labour(f"{role}:24"),
            )
        )
        before = {
            "sig": f"{key}-cons+5",
            "pdr": f"{key}-sig {pdr}+10",
            "cdr": f"{key}-pdr {cdr}+10",
            "rec": f"{key}-cdr {accept}",
        }
        if key == "st-m":
            before["rec"] = f"{key}-cdr+60"
        for stage, share in SHARES:
            plan.add(
                Item(
                    f"{key}-{stage}",
                    f"{STAGES[stage]} — {supplier}",
                    parent=group,
                    milestone=True,
                    after=links(before[stage]),
                    produces=(f"{STAGES[stage]} ({supplier})",),
                    lines=(
                        Line(
                            "l1",
                            f"{STAGES[stage]} : {share} % du contrat",
                            category=category,
                            amount=amount * share // 100,
                            delay=45,
                            subproject="MEC" if key == "st-m" else "SYS",
                        ),
                    ),
                )
            )


def offer_plan() -> Plan:
    """Give the plan of the first offer."""
    plan = parse(PLAN.read_text(encoding="utf-8"))
    _steering(plan)
    _purchases(plan)
    _subcontracts(plan)
    plan.change("prep-qual", after=links("trr st-q-cdr"))
    plan.change("rap-qual", after=links("suivi-cem suivi-clim suivi-vib st-q-rec"))
    plan.change("fai-fab", after=links("gam-ctl liv-serie-comp st-m-rec trr"))
    # The aptitude to produce is pronounced once the equipment is qualified.
    plan.change("prr", after=(*plan.items["prr"].after, ("qr", 0)))
    for lot in (1, 2):
        plan.change(f"lot{lot}-fab", after=links("prr liv-serie-cots liv-serie-pcb liv-serie-cabl"))
    return plan


def reuse_the_board(plan: Plan) -> None:
    """Change the plan to that of the second offer: the interface board is one already made."""
    for key in ("itf-spec", "itf-sch", "itf-rout", "itf-just", "cab-itf", "val-itf"):
        plan.remove(key)
    plan.add(
        Item(
            "itf-adapt",
            "Adaptation de la carte d'interfaces existante",
            parent="cd-itf",
            scope="écarts entre la carte d'un équipement précédent et le besoin",
            produces=("Dossier d'adaptation de la carte d'interfaces",),
            after=links("pdr"),
            lines=labour("ING-CARTE:70,TECH-CAO:30"),
        )
    )
    plan.add(
        Item(
            "val-reuse",
            "Validation de la carte d'interfaces réutilisée",
            parent="dev-val",
            scope="liaisons et protocoles de la carte adaptée",
            produces=("Rapport de validation de la carte d'interfaces",),
            after=links("itf-adapt cdr"),
            lines=labour("ING-VALID:60"),
        )
    )
    plan.change("int-hw", after=links("int-meca int-log val-fpga val-reuse torons"))


def days_of(months: float) -> int:
    """Give the working days of so many months of work."""
    return round(months * MONTH * 1.085)
