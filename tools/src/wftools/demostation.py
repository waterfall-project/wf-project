# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The tactical communication station: the plan of its offers, its purchases and its subcontracts.

The plan is ``demostationplan.txt``; the steering of each month, the purchases, the subcontracts,
the series and the support in service are built here, each by the rule of its kind, the same as the
drone's (``demodrone``). The radio frequency and the antennas are developed in house in the first
offer, subcontracted from the second on. The support is priced from its parameters (``support``),
nothing of it being typed by hand.
"""

from dataclasses import dataclass, replace
from math import exp
from pathlib import Path

from wftools import demodrone
from wftools.demoplan import MONTH, WEEK, Item, Line, Plan, links

PLAN = Path(__file__).with_name("demostationplan.txt")
RATE_YEAR = 2025
# The months of the realization, one task of steering and one of quality each.
MONTHS_OF_WORK = 24
UNITS = 40

# The parameters of the support in service, said in the description of the project and its tasks.
HOURS_A_YEAR = 3000
MTBF_PREDICTED = 8000
MTBF_MEASURED = 5500
REPAIR_HOURS = 6
TURNAROUND_DAYS = 60
AVAILABILITY = 0.95
# The hours a year of the steering of the support, whatever the failures.
STEERING_HOURS = 220
# What a repair consumes, and the spare unit an exchange draws on.
REPAIR_PARTS = 650
SPARE_PRICE = 24000


@dataclass(frozen=True, slots=True)
class Support:
    """What a year of support holds for a mean time between failures."""

    mtbf: int
    failures: float
    repair_hours: int
    stock: int

    def figures(self) -> str:
        """Say the computation, for the descriptions."""
        return (
            f"{UNITS} équipements, {HOURS_A_YEAR} heures par an, MTBF de {self.mtbf} heures, "
            f"MTTR {REPAIR_HOURS} heures, retour d'atelier {TURNAROUND_DAYS} jours, disponibilité "
            f"du stock {AVAILABILITY:.0%} : {self.failures:.1f} pannes par an, "
            f"{self.repair_hours} heures de réparation et {STEERING_HOURS} heures de pilotage "
            f"par an, stock de {self.stock} rechanges (loi de Poisson)"
        ).replace(".", ",")


def stock_for(mean: float, availability: float) -> int:
    """Give the least stock that covers a demand of Poisson of that mean at the availability."""
    term = total = exp(-mean)
    stock = 0
    while total < availability:
        stock += 1
        term *= mean / stock
        total += term
    return stock


def support(mtbf: int) -> Support:
    """Price a year of support from its parameters."""
    failures = UNITS * HOURS_A_YEAR / mtbf
    during_repair = failures * TURNAROUND_DAYS / 365
    return Support(
        mtbf, failures, round(failures * REPAIR_HOURS), stock_for(during_repair, AVAILABILITY)
    )


# key, label, category, unit price, quantity, weeks of the supplier, what the order follows.
type Purchase = tuple[str, str, str, int, int, int, str]

PURCHASES: tuple[Purchase, ...] = (
    ("lic", "licences des outils FPGA et logiciels", "MOY-LIC", 38000, 1, 4, "p-dev"),
    ("cots", "modules de calcul durcis (prototypes)", "ACH-COTS", 14000, 2, 10, "compo"),
    (
        "comp",
        "composants électroniques des prototypes",
        "ACH-COMP",
        24000,
        2,
        14,
        "calc-conc-sch alim-conc-sch",
    ),
    ("moy", "instrumentation du banc d'essais", "MOY-OUT", 64000, 1, 12, "spec-moy"),
    (
        "pcb",
        "circuits imprimés des prototypes",
        "ACH-PCB",
        5200,
        2,
        8,
        "calc-conc alim-conc itf-conc",
    ),
    ("meca", "pièces mécaniques du prototype", "ACH-MECA", 7800, 2, 10, "boit-plans"),
    ("cabl", "connectique et câbles des prototypes", "ACH-CABL", 2600, 2, 8, "harn"),
    ("fai", "approvisionnements du premier article", "ACH-COMP", 31000, 1, 12, "cdr"),
    ("rech", "lot initial de rechanges", "ACH-COTS", 16000, 2, 12, "cdr"),
)
# What the development of the radio frequency in house buys, in the first offer alone.
RADIO_PURCHASES: tuple[Purchase, ...] = (
    ("rfmoy", "moyens de mesure radiofréquence", "MOY-OUT", 145000, 1, 14, "rf-arch"),
    (
        "rfcomp",
        "composants radiofréquence et antennes prototypes",
        "ACH-COMP",
        38000,
        2,
        16,
        "rf-arch",
    ),
)
# The series is bought in two call-offs of 20 equipments: at the CDR, then at the TRR.
CALL_OFF = UNITS // 2
SERIES_PURCHASES: tuple[Purchase, ...] = tuple(
    (f"{key}{batch}", f"{label}, équipements {span}", category, price, CALL_OFF, weeks, follows)
    for batch, span, follows in ((1, "1 à 20", "cdr aff"), (2, "21 à 40", "trr"))
    for key, label, category, price, weeks in (
        ("kit", "kits électroniques de série", "ACH-COMP", 24100, 16),
        ("coff", "coffrets usinés de série", "ACH-MECA", 3300, 14),
        ("ant", "antennes et modules radiofréquence de série", "ACH-COTS", 7800, 18),
    )
)
MECHANICS = ("ACH-MECA",)


@dataclass(frozen=True, slots=True)
class Subcontract:
    """A subcontract: its supplier, what is ordered, and what its milestones follow."""

    key: str
    supplier: str
    what: str
    category: str
    amount: int
    follows: str
    role: str
    subproject: str
    before: tuple[str, str, str, str]


RADIO = Subcontract(
    "st-rf",
    "Hertzia Études",
    "des études radiofréquence et antennes",
    "ST-ETU",
    480000,
    "srr",
    "ING-CARTE",
    "ELE",
    ("st-rf-cons+5", "st-rf-sig+30", "st-rf-pdr+68", "st-rf-cdr+35"),
)
LABORATORY = Subcontract(
    "st-q",
    "Laboratoire Essais Montbrun",
    "des essais de qualification environnementale (CEM, climatique, vibrations)",
    "ST-QUAL",
    165000,
    "p-qual",
    "ING-IVV",
    "SYS",
    ("st-q-cons+5", "st-q-sig pdr+10", "st-q-pdr cdr+10", "q-cem q-clim q-vib"),
)
SHARES = (("sig", 20), ("pdr", 25), ("cdr", 25), ("rec", 30))
STAGES = {
    "sig": "Contractualisation",
    "pdr": "PDR fournisseur",
    "cdr": "CDR fournisseur",
    "rec": "Recette fournisseur",
}

PACKAGES = (*demodrone.PACKAGES, ("lot-mco", "Maintien en conditions opérationnelles"))
ORDER_ITEMS = (
    *demodrone.ORDER_ITEMS,
    ("liv-eq", "lot-serie", "Équipements de série", ("Équipements livrés", "PV de recette usine")),
    (
        "liv-mco",
        "lot-mco",
        "Prestations de soutien",
        ("Rapport annuel de soutien", "Modules réparés"),
    ),
)


# The field that names the predecessors, of a subtask and of a milestone.
AFTER, BEFORE = 5, 4


def _recap(plan: Plan, key: str, label: str, parent: str, scope: str) -> None:
    plan.add(Item(key, label, parent=parent, summary=True, scope=scope))


def _task(row: list[str], key: str, parent: str, after: str) -> Item:
    _, roles, label, scope, produced = row[:5]
    return Item(
        key,
        label,
        parent=parent,
        scope=scope,
        produces=tuple(produced.split(";")),
        after=links(after),
        lines=demodrone.labour(roles),
    )


def _days(named: str) -> tuple[str, int]:
    key, _, days = named.partition("~")
    return key, int(days) if days else MONTH


def parse(text: str) -> Plan:
    """Read the plan."""
    plan = Plan()
    group, top, recap = "", "", ""
    entry, previous = "", ""
    for read in text.splitlines():
        row = read.strip()
        if not row or row.startswith("#"):
            continue
        fields = [each.strip() for each in row.split("|")]
        mark = row[0]
        if mark == "@":
            key = fields[0].removeprefix("@").strip()
            held = fields[2]
            parent = held if held in plan.items else None
            plan.add(
                Item(key, fields[1], parent=parent, summary=True, package=None if parent else held)
            )
            group, top = key, top if parent else key
        elif mark == "*":
            recap = fields[0].removeprefix("*").strip()
            _recap(plan, recap, fields[1], group, fields[2])
            entry, previous = fields[3], ""
        elif mark == "-":
            named, days = _days(fields[0].removeprefix("-").strip())
            key = f"{recap}-{named}"
            after = fields[AFTER] if len(fields) > AFTER else previous or entry
            item = _task(fields, key, recap, after)
            plan.add(replace(item, days=days))
            previous = key
        elif mark == ">":
            key = fields[0].removeprefix(">").strip()
            plan.add(
                Item(
                    key,
                    fields[1],
                    parent=top,
                    milestone=True,
                    produces=(fields[3][:1].upper() + fields[3][1:],),
                    after=links(fields[BEFORE] if len(fields) > BEFORE else ""),
                    order_item=fields[2],
                    timeline=True,
                )
            )
        else:
            key, days = _days(fields[0])
            item = _task(fields, key, group, fields[5])
            plan.add(replace(item, days=days))
    return plan


def _steering(plan: Plan) -> None:
    plan.add(Item("pil", "Pilotage du projet", parent="mgt", summary=True))
    plan.add(Item("qual", "Assurance qualité du projet", parent="mgt", summary=True))
    previous = quality = "kom"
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
                lines=demodrone.labour("CDP-DA:70,IA-DA:10"),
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
                lines=demodrone.labour("ING-QPROJ:32"),
            )
        )
        quality = key


def _purchases(plan: Plan, purchases: tuple[Purchase, ...]) -> None:
    for key, label, category, price, quantity, weeks, follows in purchases:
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
                        label[:1].upper() + label[1:],
                        category=category,
                        amount=price,
                        quantity=quantity,
                        delay=60,
                        subproject="MEC" if category in MECHANICS else "ELE",
                        engaged_by=order,
                    ),
                ),
            )
        )


def _subcontract(plan: Plan, each: Subcontract) -> None:
    key = each.key
    plan.add(
        Item(
            key,
            f"{each.supplier} : sous-traitance {each.what}",
            parent="st",
            summary=True,
        )
    )
    plan.add(
        Item(
            f"{key}-spec",
            f"Spécification pour le fournisseur — {each.supplier}",
            parent=key,
            scope=f"cahier des charges {each.what}",
            produces=(f"Cahier des charges {each.supplier}",),
            after=links(each.follows),
            days=2 * WEEK,
            lines=demodrone.labour(f"{each.role}:70"),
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
            lines=demodrone.labour(f"{each.role}:24"),
        )
    )
    for (stage, share), before in zip(SHARES, each.before, strict=True):
        plan.add(
            Item(
                f"{key}-{stage}",
                f"{STAGES[stage]} — {each.supplier}",
                parent=key,
                milestone=True,
                after=links(before),
                produces=(f"{STAGES[stage]} ({each.supplier})",),
                lines=(
                    Line(
                        "l1",
                        f"{STAGES[stage]} : {share} % du contrat",
                        category=each.category,
                        amount=each.amount * share // 100,
                        delay=45,
                        subproject=each.subproject,
                    ),
                ),
            )
        )


def _base() -> Plan:
    plan = parse(PLAN.read_text(encoding="utf-8"))
    _steering(plan)
    plan.add(Item("appro", "Approvisionnements", summary=True))
    _purchases(plan, PURCHASES)
    plan.add(Item("st", "Sous-traitance", summary=True))
    _subcontract(plan, LABORATORY)
    return plan


def _link(plan: Plan, key: str, more: str) -> None:
    plan.change(key, after=(*plan.items[key].after, *links(more)))


def _unlink(plan: Plan, key: str, less: str) -> None:
    plan.change(key, after=tuple(each for each in plan.items[key].after if each[0] != less))


def first_offer() -> Plan:
    """Give the plan of the first offer: the radio frequency and the antennas developed in house."""
    plan = _base()
    _purchases(plan, RADIO_PURCHASES)
    _unlink(plan, "fai-fab-cartes", "st-rf-rec")
    _link(plan, "fai-fab-cartes", "rf-mise")
    _link(plan, "cdr", "rf-emr rf-ant")
    _link(plan, "int-hw-radio", "rf-mise")
    return plan


def second_offer() -> Plan:
    """Give the plan of the second offer: the radio frequency and the antennas subcontracted."""
    plan = _base()
    for key in [each for each in plan.items if each == "rf-int" or each.startswith("rf-")]:
        plan.remove(key)
    _subcontract(plan, RADIO)
    _link(plan, "pdr", "st-rf-pdr+3")
    _link(plan, "cdr", "st-rf-cdr+5")
    _link(plan, "int-hw-radio", "st-rf-rec")
    return plan


def third_offer() -> Plan:
    """Give the plan of the third offer: the qualification runs beside the first article."""
    plan = second_offer()
    _unlink(plan, "fai-fab-cartes", "qr")
    _link(plan, "fai-fab-cartes", "trr")
    return plan


SERIES_LOTS = 4
LOT_SIZE = UNITS // SERIES_LOTS


def affirm(plan: Plan) -> None:
    """Add the optional tranches once affirmed: the series of 40 equipments and the support."""
    plan.add(
        Item(
            "aff",
            "Affermissement des tranches de série et de soutien",
            parent="serie",
            milestone=True,
            after=links("pdr+5"),
            produces=("Avenant d'affermissement",),
            timeline=True,
        )
    )
    _purchases(plan, SERIES_PURCHASES)
    plan.add(Item("serie-prod", "Production des 40 équipements", parent="serie", summary=True))
    _series(plan)
    _support(plan)


def _series(plan: Plan) -> None:
    plan.add(
        Item(
            "ordo-serie",
            "Ordonnancement de la série",
            parent="serie-prod",
            scope="lancements, approvisionnements et flux",
            produces=("Plan de production",),
            after=links("aff prr"),
            days=2 * WEEK,
            lines=demodrone.labour("ORDO:60,ING-METH:24"),
        )
    )
    previous = "ordo-serie liv-kit1 liv-coff1 liv-ant1"
    for lot in range(1, SERIES_LOTS + 1):
        first, last = (lot - 1) * LOT_SIZE + 1, lot * LOT_SIZE
        key = f"lot{lot}"
        _recap(
            plan,
            key,
            f"Lot {lot} (équipements {first} à {last})",
            "serie-prod",
            "montage, intégration et recette d'un lot de dix équipements",
        )
        steps = (
            (
                "mont",
                "Câblage des cartes",
                "MONT-CABL:200,TECH-INDUS:20",
                2 * WEEK,
                "Cartes montées",
            ),
            ("integ", "Intégration des coffrets", "MONT-CABL:100", 2 * WEEK, "Coffrets intégrés"),
            ("rec", "Recette usine", "TECH-ESSAI:120,CTRL-ENT:32", WEEK, "PV de recette"),
        )
        before = previous
        if lot == 1 + SERIES_LOTS // 2:
            before = f"{previous} liv-kit2 liv-coff2 liv-ant2"
        for suffix, label, roles, days, produced in steps:
            name = f"{key}-{suffix}"
            plan.add(
                Item(
                    name,
                    f"{label} du lot {lot}",
                    parent=key,
                    scope=f"{label.lower()} des équipements {first} à {last}",
                    produces=(f"{produced} du lot {lot}",),
                    after=links(before),
                    days=days,
                    lines=demodrone.labour(roles),
                )
            )
            before = name
        previous = f"{key}-integ"
    # An order item is borne by one task: that of the last delivery.
    for key, label, follows, order_item in (
        ("liv-20", "Livraison des équipements 1 à 20", "lot2-rec", None),
        ("liv-40", "Livraison des équipements 21 à 40", "lot4-rec", "liv-eq"),
    ):
        plan.add(
            Item(
                key,
                label,
                parent="serie",
                milestone=True,
                after=links(follows),
                produces=(label,),
                order_item=order_item,
                timeline=True,
            )
        )
    _unlink(plan, "pv-rec", "prr")
    _link(plan, "pv-rec", "liv-40")


def _support(plan: Plan) -> None:
    year = support(MTBF_PREDICTED)
    _purchases(
        plan,
        (
            (
                "rmco",
                "stock de rechanges de soutien",
                "ACH-COTS",
                SPARE_PRICE,
                year.stock,
                10,
                "lot3-rec",
            ),
        ),
    )
    plan.add(Item("mco", "Maintien en conditions opérationnelles", summary=True, package="lot-mco"))
    previous = "recette liv-rmco"
    for number in (1, 2):
        key = f"mco-an{number}"
        plan.add(
            Item(
                key,
                f"Soutien en service — année {number}",
                parent="mco",
                scope=f"forfait annuel : {year.figures()}",
                produces=(f"Rapport annuel de soutien n°{number}",),
                after=links(previous),
                days=12 * MONTH,
                lines=support_lines(year),
            )
        )
        previous = key


def support_lines(year: Support) -> tuple[Line, ...]:
    """Give the lines of a year of support."""
    steering, repair = demodrone.labour(f"ING-SOUT:{STEERING_HOURS},TECH-ESSAI:{year.repair_hours}")
    parts = Line(
        "l3",
        "Pièces de rechange des réparations",
        category="ACH-COMP",
        amount=REPAIR_PARTS,
        quantity=round(year.failures),
        delay=60,
        subproject="SLI",
    )
    return (steering, repair, parts)


__all__ = [
    "MONTHS_OF_WORK",
    "ORDER_ITEMS",
    "PACKAGES",
    "RATE_YEAR",
    "Item",
    "affirm",
    "first_offer",
    "second_offer",
    "support",
    "support_lines",
    "third_offer",
]
