# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The helicopter health monitoring system: the plans of its offers, tranche by tranche.

The plan is ``demohelicoplan.txt``, in the syntax of the station's; the steering of each semester,
the purchases, the subcontracts and the two optional tranches — the series and the support in
service — are built here, each by the rule of its kind, as the drone's and the station's. The affair
is still an offer: a purchase bears the time its supplier announced, not an acknowledgement. The
sensors are developed in house in the first offer and bought qualified from the second on; the
third runs the qualification beside the flights; the fourth takes the hypotheses negotiated with
the client. The support is priced from its parameters (``support``), nothing of it typed by hand.
"""

from dataclasses import dataclass, replace
from math import ceil
from pathlib import Path

from wftools import demodrone, demostation
from wftools.demoplan import MONTH, WEEK, Item, Line, Plan, links

PLAN = Path(__file__).with_name("demohelicoplan.txt")
SEMESTER = 6 * MONTH
YEAR = 12 * MONTH

# The parameters of the support in service, said in the description of the project and its tasks.
HOURS_A_YEAR = 350
MTBF = 2400
REPAIR_HOURS = 8
TURNAROUND_DAYS = 60
AVAILABILITY = 0.95
# The hours a year of the steering of the support, whatever the failures.
STEERING_HOURS = 260
# What a repair consumes, and the spare set an exchange draws on.
REPAIR_PARTS = 2800
SPARE_PRICE = 61000
SERIES_LOTS = 2


@dataclass(frozen=True, slots=True)
class Hypotheses:
    """What an offer supposes: who makes the sensors, how the trials run, what the client gives."""

    sensors_in_house: bool
    parallel: bool
    negotiated: bool
    fleet: int
    support_years: int


FIRST = Hypotheses(
    sensors_in_house=True, parallel=False, negotiated=False, fleet=24, support_years=5
)
SECOND = replace(FIRST, sensors_in_house=False)
THIRD = replace(SECOND, parallel=True)
FOURTH = replace(THIRD, negotiated=True, fleet=20, support_years=3)


@dataclass(frozen=True, slots=True)
class Support:
    """What a year of support holds for a fleet."""

    fleet: int
    failures: float
    repair_hours: int
    stock: int

    def figures(self) -> str:
        """Say the computation, for the descriptions."""
        return (
            f"{self.fleet} ensembles embarqués, {HOURS_A_YEAR} heures de vol par an, MTBF de "
            f"{MTBF} heures, MTTR {REPAIR_HOURS} heures, retour d'atelier {TURNAROUND_DAYS} "
            f"jours, disponibilité du stock {AVAILABILITY:.0%} : {self.failures:.1f} pannes par "
            f"an, {self.repair_hours} heures de réparation et {STEERING_HOURS} heures de pilotage "
            f"par an, stock de {self.stock} rechanges (loi de Poisson)"
        ).replace(".", ",")


def support(fleet: int) -> Support:
    """Price a year of support from its parameters."""
    failures = fleet * HOURS_A_YEAR / MTBF
    during_repair = failures * TURNAROUND_DAYS / 365
    stock = demostation.stock_for(during_repair, AVAILABILITY)
    return Support(fleet, failures, round(failures * REPAIR_HOURS), stock)


@dataclass(frozen=True, slots=True)
class Purchase:
    """A purchase: what is bought, at what price, in what time, and what its order follows."""

    key: str
    label: str
    category: str
    price: int
    quantity: int
    weeks: int
    follows: str
    subproject: str = "ELE"


PURCHASES = (
    Purchase("lic", "licences des outils FPGA et logiciels", "MOY-LIC", 85000, 1, 4, "p-dev"),
    Purchase("cots", "modules de calcul durcis (prototypes)", "ACH-COTS", 18000, 3, 16, "compo"),
    Purchase(
        "comp",
        "composants et circuits imprimés des prototypes",
        "ACH-COMP",
        51000,
        3,
        26,
        "acq-sch calc-sch",
    ),
    Purchase(
        "moy",
        "instrumentation du banc d'essais et simulateur de signaux",
        "MOY-OUT",
        185000,
        1,
        16,
        "spec-moy",
        "SYS",
    ),
    Purchase(
        "meca", "pièces mécaniques des prototypes", "ACH-MECA", 16000, 3, 12, "boit-plans", "MEC"
    ),
    Purchase(
        "cabl",
        "connectique et câbles des harnais prototypes",
        "ACH-CABL",
        22000,
        2,
        14,
        "harn",
        "MEC",
    ),
    Purchase("fai", "approvisionnements du premier article", "ACH-COMP", 78000, 1, 26, "cdr"),
    Purchase("rech", "lot initial de rechanges", "ACH-COTS", 52000, 2, 20, "cdr", "SLI"),
)
# The ground station is hosted by Acme until the client takes it on its own means (fourth offer).
SERVERS = Purchase(
    "srv", "serveurs et postes de la station sol", "ACH-COTS", 64000, 1, 8, "sol-arch", "SYS"
)
# What the development of the sensors in house buys, in the first offer alone.
SENSOR_PURCHASES = (
    Purchase(
        "captproto",
        "éléments sensibles et pièces des capteurs prototypes",
        "ACH-COMP",
        38000,
        4,
        20,
        "capt-arch",
    ),
    Purchase(
        "banchuile",
        "banc d'huile et pot vibrant d'étalonnage",
        "MOY-OUT",
        260000,
        1,
        24,
        "capt-arch",
    ),
)
# The sensors bought qualified, from the second offer on: two sets for the prototypes.
QUALIFIED_SENSORS = Purchase(
    "capt",
    "capteurs aéronautiques qualifiés (prototypes)",
    "ACH-COTS",
    47000,
    2,
    22,
    "st-capt-sig",
)
# The set the qualification runs on while the first one flies, from the third offer on.
SECOND_SET = Purchase(
    "lot2",
    "second ensemble prototype, pour la qualification",
    "ACH-COMP",
    68000,
    1,
    26,
    "cdr",
)

LABORATORY = demostation.Subcontract(
    "st-q",
    "Laboratoire Essais Montbrun",
    "des essais de qualification environnementale (CEM, foudre, climatique, vibrations)",
    "ST-QUAL",
    310000,
    "p-qual",
    "ING-IVV",
    "SYS",
    ("st-q-cons+5", "st-q-sig pdr+10", "st-q-pdr cdr+10", "q-cem q-clim q-vib"),
)
WORKSHOP = demostation.Subcontract(
    "st-inst",
    "Atelier aéronautique Lussange",
    "de la modification, de l'entretien et de la mise en œuvre de l'hélicoptère d'essai",
    "ST-TRAV",
    420000,
    "p-vol",
    "ING-MECA",
    "MEC",
    ("st-inst-cons+5", "st-inst-sig dos-inst+10", "st-inst-pdr inst-helico", "vol-camp2"),
)
SENSORS = demostation.Subcontract(
    "st-capt",
    "Capteurs Orvane",
    "de l'adaptation et de la qualification des accéléromètres et des capteurs de particules",
    "ST-ETU",
    560000,
    "spec-capt",
    "ING-VALID",
    "ELE",
    ("st-capt-cons+5", "st-capt-sig+60", "st-capt-pdr+80", "st-capt-cdr+80"),
)

PACKAGES = (
    ("lot-mgt", "Management de projet"),
    ("lot-cp", "Conception préliminaire"),
    ("lot-cd", "Conception détaillée"),
    ("lot-dev", "Développement"),
    ("lot-ivvq", "Intégration, vérification, validation et qualification"),
    ("lot-serie", "Premier de série"),
    ("lot-clot", "Recette et clôture"),
    ("lot-opt-serie", "Tranche optionnelle 1 — production en série"),
    ("lot-opt-mco", "Tranche optionnelle 2 — maintien en conditions opérationnelles"),
)
# The work packages of the optional tranches: what is not theirs is the firm tranche.
OPTIONS = ("lot-opt-serie", "lot-opt-mco")
ORDER_ITEMS = (
    *demodrone.ORDER_ITEMS,
    (
        "liv-eq",
        "lot-opt-serie",
        "Ensembles embarqués de série",
        ("Ensembles embarqués livrés", "PV de recette usine"),
    ),
    (
        "liv-mco",
        "lot-opt-mco",
        "Prestations de soutien",
        ("Rapport annuel de soutien", "Ensembles réparés"),
    ),
)


def _steering(plan: Plan, semesters: int) -> None:
    plan.add(Item("pil", "Pilotage et assurance qualité du projet", parent="mgt", summary=True))
    previous = "kom"
    for semester in range(1, semesters + 1):
        key = f"pil-{semester:02d}"
        plan.add(
            Item(
                key,
                f"Pilotage et suivi qualité — semestre {semester}",
                parent="pil",
                scope="tenue du planning et des coûts, revues d'avancement, relation client, "
                "audits et suivi des fournisseurs",
                produces=(
                    f"Rapports d'avancement du semestre {semester}",
                    f"Bilan qualité du semestre {semester}",
                ),
                after=((previous, 0),),
                days=SEMESTER,
                lines=demodrone.labour("CDP-DA:380,IA-DA:60,ING-QPROJ:180"),
            )
        )
        previous = key


def _purchase(plan: Plan, each: Purchase, parent: str = "appro") -> None:
    order = f"cmd-{each.key}"
    plan.add(
        Item(
            order,
            f"Commande de {each.label}",
            parent=parent,
            milestone=True,
            after=links(each.follows),
            note=f"Délai annoncé par le fournisseur à la consultation : {each.weeks} semaines.",
            produces=(f"Commande passée ({each.label})",),
        )
    )
    plan.add(
        Item(
            f"liv-{each.key}",
            f"Livraison de {each.label}",
            parent=parent,
            milestone=True,
            after=((order, each.weeks * WEEK),),
            produces=(f"Réception : {each.label}",),
            lines=(
                Line(
                    "l1",
                    each.label[:1].upper() + each.label[1:],
                    category=each.category,
                    amount=each.price,
                    quantity=each.quantity,
                    delay=60,
                    subproject=each.subproject,
                    engaged_by=order,
                ),
            ),
        )
    )


def _subcontract(plan: Plan, each: demostation.Subcontract) -> None:
    key = each.key
    plan.add(Item(key, f"{each.supplier} : sous-traitance {each.what}", parent="st", summary=True))
    plan.add(
        Item(
            f"{key}-spec",
            f"Spécification pour le fournisseur — {each.supplier}",
            parent=key,
            scope=f"cahier des charges {each.what}",
            produces=(f"Cahier des charges {each.supplier}",),
            after=links(each.follows),
            days=2 * WEEK,
            lines=demodrone.labour(f"{each.role}:90"),
        )
    )
    plan.add(
        Item(
            f"{key}-cons",
            f"Consultation — {each.supplier}",
            parent=key,
            scope="consultation, comparaison des offres et choix",
            produces=(f"Dossier de choix : {each.supplier}",),
            after=((f"{key}-spec", 0),),
            days=2 * WEEK,
            lines=demodrone.labour(f"{each.role}:30,ACHETEUR:30"),
        )
    )
    for (stage, share), before in zip(demostation.SHARES, each.before, strict=True):
        label = demostation.STAGES[stage]
        plan.add(
            Item(
                f"{key}-{stage}",
                f"{label} — {each.supplier}",
                parent=key,
                milestone=True,
                after=links(before),
                produces=(f"{label} ({each.supplier})",),
                lines=(
                    Line(
                        "l1",
                        f"{label} : {share} % du contrat",
                        category=each.category,
                        amount=each.amount * share // 100,
                        delay=45,
                        subproject=each.subproject,
                    ),
                ),
            )
        )


def _link(plan: Plan, key: str, more: str) -> None:
    plan.change(key, after=(*plan.items[key].after, *links(more)))


def _unlink(plan: Plan, key: str, less: str) -> None:
    plan.change(key, after=tuple(each for each in plan.items[key].after if each[0] != less))


def _series(plan: Plan, given: Hypotheses) -> None:
    """Add the first optional tranche: the series of the fleet, in four lots."""
    fleet, size = given.fleet, given.fleet // SERIES_LOTS
    plan.add(
        Item(
            "opt-serie",
            f"Tranche optionnelle 1 — production en série de {fleet} ensembles embarqués",
            summary=True,
            package="lot-opt-serie",
        )
    )
    sensors = (
        Purchase("spieces", "pièces des capteurs de série", "ACH-COMP", 21000, fleet, 24, "prr")
        if given.sensors_in_house
        else Purchase("scapt", "capteurs qualifiés de série", "ACH-COTS", 23500, fleet, 24, "prr")
    )
    bought = (
        Purchase("skit", "kits électroniques de série", "ACH-COMP", 15500, fleet, 26, "prr"),
        sensors,
        Purchase(
            "sboit",
            "boîtiers, supports et harnais de série",
            "ACH-MECA",
            9800,
            fleet,
            18,
            "prr",
            "MEC",
        ),
    )
    for each in bought:
        _purchase(plan, each, "opt-serie")
    plan.add(
        Item(
            "ordo-serie",
            "Ordonnancement de la série",
            parent="opt-serie",
            scope="lancements, approvisionnements et flux",
            produces=("Plan de production",),
            after=links("prr"),
            lines=demodrone.labour("ORDO:110,ING-METH:40"),
        )
    )
    steps = [
        ("mont", "Câblage des cartes", f"MONT-CABL:{26 * size},TECH-INDUS:20", "Cartes montées"),
        ("integ", "Intégration des ensembles", f"MONT-CABL:{18 * size}", "Ensembles intégrés"),
        ("rec", "Recette usine", f"TECH-ESSAI:{12 * size},CTRL-ENT:{4 * size}", "PV de recette"),
    ]
    if given.sensors_in_house:
        made = f"MONT-CABL:{22 * size},TECH-ESSAI:{14 * size}"
        steps.insert(1, ("capt", "Montage et étalonnage des capteurs", made, "Capteurs étalonnés"))
    previous = f"ordo-serie liv-skit liv-{sensors.key} liv-sboit"
    for lot in range(1, SERIES_LOTS + 1):
        first, last = (lot - 1) * size + 1, lot * size
        key = f"lot{lot}"
        plan.add(
            Item(
                key,
                f"Lot {lot} (ensembles {first} à {last})",
                parent="opt-serie",
                summary=True,
                scope=f"montage, intégration et recette d'un lot de {size} ensembles embarqués",
            )
        )
        before = previous
        for suffix, label, roles, produced in steps:
            name = f"{key}-{suffix}"
            plan.add(
                Item(
                    name,
                    f"{label} du lot {lot}",
                    parent=key,
                    scope=f"{label.lower()} des ensembles {first} à {last}",
                    produces=(f"{produced} du lot {lot}",),
                    after=links(before),
                    days=2 * WEEK,
                    lines=demodrone.labour(roles),
                )
            )
            before = name
        previous = f"{key}-integ"
    half = SERIES_LOTS // 2
    # An order item is borne by one task: that of the last delivery.
    for key, span, half_of, follows, order_item in (
        ("liv-mi", f"1 à {half * size}", "première", f"lot{half}-rec", None),
        (
            "liv-flotte",
            f"{half * size + 1} à {fleet}",
            "seconde",
            f"lot{SERIES_LOTS}-rec",
            "liv-eq",
        ),
    ):
        plan.add(
            Item(
                key,
                f"Livraison des ensembles {span}",
                parent="opt-serie",
                milestone=True,
                after=links(follows),
                produces=(f"Ensembles de la {half_of} moitié de la flotte livrés",),
                order_item=order_item,
                timeline=True,
            )
        )


def support_lines(year: Support) -> tuple[Line, ...]:
    """Give the lines of a year of support."""
    steering, repair = demodrone.labour(f"ING-SOUT:{STEERING_HOURS},TECH-ESSAI:{year.repair_hours}")
    parts = Line(
        "l3",
        "Pièces et capteurs de remplacement",
        category="ACH-COMP",
        amount=REPAIR_PARTS,
        quantity=round(year.failures),
        delay=60,
        subproject="SLI",
    )
    return (steering, repair, parts)


def _support(plan: Plan, given: Hypotheses) -> None:
    """Add the second optional tranche: the support in service, a lump sum a year."""
    year = support(given.fleet)
    plan.add(
        Item(
            "opt-mco",
            "Tranche optionnelle 2 — maintien en conditions opérationnelles, "
            f"{given.support_years} ans",
            summary=True,
            package="lot-opt-mco",
        )
    )
    stock = Purchase(
        "rmco",
        "stock de rechanges de soutien",
        "ACH-COTS",
        SPARE_PRICE,
        year.stock,
        20,
        f"lot{SERIES_LOTS - 1}-rec",
        "SLI",
    )
    _purchase(plan, stock, "opt-mco")
    previous = "liv-flotte liv-rmco"
    for number in range(1, given.support_years + 1):
        key = f"mco-an{number}"
        plan.add(
            Item(
                key,
                f"Soutien en service — année {number}",
                parent="opt-mco",
                scope=f"forfait annuel : {year.figures()}",
                produces=(f"Rapport annuel de soutien n°{number}",),
                after=links(previous),
                days=YEAR,
                lines=support_lines(year),
            )
        )
        previous = key


def _sensors_in_house(plan: Plan) -> None:
    for each in SENSOR_PURCHASES:
        _purchase(plan, each)
    _link(plan, "cdr", "capt-elec capt-meca capt-acc")
    _link(plan, "int-hw-capt", "capt-carac")


def _sensors_bought(plan: Plan) -> None:
    for key in [each for each in plan.items if each.startswith("capt-")]:
        plan.remove(key)
    _subcontract(plan, SENSORS)
    _purchase(plan, QUALIFIED_SENSORS)
    _link(plan, "pdr", "st-capt-pdr+3")
    _link(plan, "cdr", "st-capt-cdr+5")
    _link(plan, "int-hw-capt", "st-capt-rec liv-capt")


def _parallel(plan: Plan) -> None:
    """Run the installation beside the validation, the qualification beside the flights."""
    _purchase(plan, SECOND_SET)
    plan.change("inst-helico", after=links("trr st-inst-pdr"))
    _link(plan, "vol-sol", "non-reg")
    plan.change("prep-qual", after=links("trr st-q-cdr liv-lot2"))
    _unlink(plan, "fai-fab", "qr")
    _link(plan, "fai-fab", "rap-vol")


def _negotiated(plan: Plan) -> None:
    """Take what the client gives: its vibration signatures, and the means of the station."""
    plan.change(
        "vol-camp1",
        label="Campagne de vols 1 : recalage des signatures",
        scope="recalage des signatures fournies par le client, 25 heures de vol",
        days=30,
        lines=demodrone.labour("ING-IVV:170,TECH-ESSAI:80"),
    )
    plan.change("seuils", days=30, lines=demodrone.labour("ING-CALC:180,ARCH-SYS:70"))
    plan.change("algo-vib", days=40, lines=demodrone.labour("ARCH-SYS:130,ING-CALC:200"))


def offer(given: Hypotheses) -> Plan:
    """Give the plan of an offer from what it supposes."""
    plan = demostation.parse(PLAN.read_text(encoding="utf-8"))
    plan.add(Item("appro", "Approvisionnements", summary=True))
    for each in PURCHASES:
        _purchase(plan, each)
    if not given.negotiated:
        _purchase(plan, SERVERS)
    plan.add(Item("st", "Sous-traitance", summary=True))
    _subcontract(plan, LABORATORY)
    _subcontract(plan, WORKSHOP)
    if given.sensors_in_house:
        _sensors_in_house(plan)
    else:
        _sensors_bought(plan)
    if given.parallel:
        _parallel(plan)
    if given.negotiated:
        _negotiated(plan)
    _steering(plan, ceil(plan.schedule()["recette"][1] / SEMESTER))
    _series(plan, given)
    _support(plan, given)
    return plan


def months(plan: Plan, key: str = "recette") -> float:
    """Give the months from the start of the planning to the end of a task."""
    return plan.schedule()[key][1] / MONTH


def firm(plan: Plan) -> Plan:
    """Give the tasks of the firm tranche alone: those of no optional work package."""

    def package(key: str) -> str | None:
        item = plan.items[key]
        return package(item.parent) if item.parent is not None else item.package

    return Plan({key: item for key, item in plan.items.items() if package(key) not in OPTIONS})


__all__ = [
    "FIRST",
    "FOURTH",
    "ORDER_ITEMS",
    "PACKAGES",
    "SECOND",
    "SENSORS",
    "THIRD",
    "Hypotheses",
    "Item",
    "firm",
    "months",
    "offer",
    "support",
    "support_lines",
]
