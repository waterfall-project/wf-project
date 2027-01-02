# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The flight recorder: the plans of its five offers, its purchases, its subcontract, its changes.

The plan is ``demorecorderplan.txt``, read by the reader of the communication station
(``demostation.parse``); the steering of each quarter, the purchases and the subcontract are built
here, each by the rule of its kind, the same as the drone's (``demodrone``). The project is a long
one — four years and more —, so its steering is a task a quarter, as many as its plan lasts.

The five offers differ by what each optimises: the means of the crash survival tests built in
house, then subcontracted; the acquisition board designed anew, then one already made; the long
purchases ordered at the CDR and the first article after the qualification, then both brought
forward; three prototypes, then two. The series and the support in service are optional tranches
nobody has affirmed: every offer bears them in work packages of their own, the same from the first
to the last — the series in lots after the PRR, the support a lump sum a year priced from its
parameters (``support``) —, and the order leaves them in the plan, past the firm tranche.
"""

from dataclasses import dataclass
from math import ceil
from pathlib import Path

from wftools import demodrone, demohelico, demostation
from wftools.demoplan import MONTH, WEEK, Item, Line, Plan, links

PLAN = Path(__file__).with_name("demorecorderplan.txt")
# A quarter of work, in working days: the length of a task of steering.
QUARTER = 60
PROTOTYPES_FIRST, PROTOTYPES_LAST = 3, 2

# The parameters of the support in service, said in the description of the project.
AIRCRAFT = 24
UNITS = 2 * AIRCRAFT
HOURS_A_YEAR = 2800
MTBF = 15000
REPAIR_HOURS = 5
TURNAROUND_DAYS = 45
AVAILABILITY = 0.95
# The hours a year of the steering of the support, whatever the failures.
STEERING_HOURS = 160
# What a repair consumes, and the spare unit an exchange draws on.
REPAIR_PARTS = 1800
SPARE_PRICE = 46000
# The optional tranches: the series in lots of as many recorders, the support a task a year.
SERIES_LOTS = 4
LOT_SIZE = UNITS // SERIES_LOTS
SUPPORT_YEARS = 5
YEAR = 12 * MONTH


@dataclass(frozen=True, slots=True)
class Support:
    """What a year of support holds, and the stock of spares it draws on."""

    failures: float
    repair_hours: int
    stock: int

    def figures(self) -> str:
        """Say the computation, for the descriptions."""
        return (
            f"{UNITS} enregistreurs, {HOURS_A_YEAR} heures de vol par an, MTBF de {MTBF} heures, "
            f"MTTR {REPAIR_HOURS} heures, retour d'atelier {TURNAROUND_DAYS} jours, disponibilité "
            f"du stock {AVAILABILITY:.0%} : {self.failures:.1f} pannes par an, "
            f"{self.repair_hours} heures de réparation et {STEERING_HOURS} heures de pilotage "
            f"par an, stock de {self.stock} rechanges (loi de Poisson)"
        ).replace(".", ",")

    def yearly(self, steering_rate: float, repair_rate: float) -> int:
        """Give the price of a year of support, at the hourly rates of its two roles."""
        labour = STEERING_HOURS * steering_rate + self.repair_hours * repair_rate
        return round(labour + REPAIR_PARTS * round(self.failures))


def support() -> Support:
    """Price a year of support from its parameters."""
    failures = UNITS * HOURS_A_YEAR / MTBF
    during_repair = failures * TURNAROUND_DAYS / 365
    return Support(
        failures,
        round(failures * REPAIR_HOURS),
        demostation.stock_for(during_repair, AVAILABILITY),
    )


# key, label, category, unit price, quantity, weeks of the supplier, what the order follows.
type Purchase = tuple[str, str, str, int, int, int, str]


def purchases(prototypes: int, memory_follows: str) -> tuple[Purchase, ...]:
    """Give the purchases of a plan: for so many prototypes, the memory ordered after a review."""
    return (
        ("lic", "licences des outils de développement", "MOY-LIC", 64000, 1, 4, "p-dev"),
        ("bal", "balises de localisation sous-marine", "ACH-COTS", 8500, prototypes, 12, "compo"),
        (
            "mem",
            "modules de mémoire qualifiés des prototypes",
            "ACH-COMP",
            36000,
            prototypes,
            30,
            memory_follows,
        ),
        (
            "comp",
            "composants électroniques des prototypes",
            "ACH-COMP",
            31000,
            prototypes,
            16,
            "trait-conc-sch alim-spec",
        ),
        ("moy", "instrumentation du banc d'essais", "MOY-OUT", 98000, 1, 12, "spec-moy"),
        (
            "pcb",
            "circuits imprimés des prototypes",
            "ACH-PCB",
            7400,
            prototypes,
            8,
            "acq-conc aud-conc trait-conc alim-conc",
        ),
        (
            "meca",
            "pièces mécaniques des boîtiers prototypes",
            "ACH-MECA",
            9200,
            prototypes,
            10,
            "boit-plans",
        ),
        ("cabl", "connectique et câbles des prototypes", "ACH-CABL", 3100, prototypes, 8, "harn"),
        (
            "caps",
            "pièces de la maquette de la capsule (blindage, isolant)",
            "ACH-MECA",
            48000,
            1,
            16,
            "caps-plans",
        ),
        (
            "capsq",
            "pièces des capsules de qualification",
            "ACH-MECA",
            41000,
            prototypes + 1,
            28,
            "cdr",
        ),
        ("fai", "approvisionnements du premier article", "ACH-COMP", 82000, 1, 20, "cdr"),
    )


# What the crash survival tests done in house buy, in the first offer alone.
SURVIVAL_MEANS: Purchase = (
    "surv",
    "four d'essai au feu, banc de choc et cuve d'immersion",
    "MOY-OUT",
    560000,
    1,
    24,
    "surv-spec",
)
# What the second mock-up of the capsule buys, once the fire test has failed.
SECOND_MOCK_UP: Purchase = (
    "isol",
    "pièces de la seconde maquette de la capsule (isolant renforcé, coque)",
    "ACH-MECA",
    52000,
    1,
    6,
    "caps-ess-dep+30",
)
# What the series buys, in one call-off at the PRR: the memory sets its time.
SERIES_PURCHASES: tuple[Purchase, ...] = (
    (
        "skit",
        "kits électroniques et mémoires qualifiées de série",
        "ACH-COMP",
        17500,
        UNITS,
        30,
        "prr",
    ),
    ("scaps", "pièces des capsules et des boîtiers de série", "ACH-MECA", 9800, UNITS, 28, "prr"),
    ("sbal", "balises de localisation sous-marine de série", "ACH-COTS", 5200, UNITS, 12, "prr"),
)
MECHANICS = ("ACH-MECA",)

SUPPLIER = "Laboratoire Essais Montbrun"
# The laboratory qualifies the environment alone in the first offer, the crash survival too after.
ENVIRONMENT = demostation.Subcontract(
    "st-q",
    SUPPLIER,
    "des essais de qualification d'environnement (vibrations, climatique, CEM, foudre)",
    "ST-QUAL",
    250000,
    "p-qual",
    "ING-IVV",
    "SYS",
    ("st-q-cons+5", "st-q-sig pdr+10", "st-q-pdr cdr+10", "q-cem"),
)
SURVIVAL = demostation.Subcontract(
    "st-q",
    SUPPLIER,
    "des essais de qualification d'environnement et de survie à l'accident (vibrations, "
    "climatique, CEM, foudre, choc, feu, immersion)",
    "ST-QUAL",
    430000,
    "p-qual",
    "ING-IVV",
    "SYS",
    ("st-q-cons+5", "st-q-sig pdr+10", "st-q-pdr cdr+10", "q-cem q-relec"),
)
# What the laboratory bills for the fire test done again.
SECOND_FIRE_TEST = 34000
SHARES = demostation.SHARES
STAGES = demostation.STAGES

# The work packages are the helicopter's: those of the firm tranche, and one an optional tranche.
PACKAGES = demohelico.PACKAGES
OPTIONS = demohelico.OPTIONS
ORDER_ITEMS = (
    *demodrone.ORDER_ITEMS,
    (
        "liv-eq",
        "lot-opt-serie",
        "Enregistreurs de série",
        ("Enregistreurs livrés", "PV de recette usine"),
    ),
    (
        "liv-mco",
        "lot-opt-mco",
        "Prestations de soutien",
        ("Rapport annuel de soutien", "Enregistreurs réparés"),
    ),
)


def _steering(plan: Plan, first: int, last: int) -> None:
    """Add the steering, quality follow-up included, of the quarters from one to another."""
    for quarter in range(first, last + 1):
        before = "kom" if quarter == 1 else None
        plan.add(
            Item(
                f"pil-{quarter:02d}",
                f"Pilotage et suivi qualité — trimestre {quarter}",
                parent="pil",
                scope="tenue du planning et des coûts, revues mensuelles, relation client, "
                "audits, traitement des écarts, suivi des fournisseurs",
                produces=(
                    f"Rapports d'avancement du trimestre {quarter}",
                    f"Bilan qualité du trimestre {quarter}",
                ),
                after=((before or f"pil-{quarter - 1:02d}", 0),),
                days=QUARTER,
                lines=demodrone.labour("CDP-DA:210,IA-DA:30,ING-QPROJ:100"),
            )
        )


def quarters(plan: Plan) -> int:
    """Count the quarters of steering a plan holds."""
    return sum(1 for key in plan.items if key.startswith("pil-"))


def extend_steering(plan: Plan, more: int) -> None:
    """Add quarters of steering to a plan that lasts longer than it said."""
    held = quarters(plan)
    _steering(plan, held + 1, held + more)


def _steered(plan: Plan) -> Plan:
    """Add the steering of a plan: a task a quarter, as many as the plan lasts."""
    plan.add(Item("pil", "Pilotage et assurance qualité du projet", parent="mgt", summary=True))
    _steering(plan, 1, ceil(plan.schedule()["recette"][1] / QUARTER))
    return plan


def add_purchase(
    plan: Plan, purchase: Purchase, *, option: str | None = None, subproject: str | None = None
) -> None:
    """Add a purchase: the milestone of its order, that of its delivery, which bears its line.

    A purchase of an optional tranche hangs under it, and nobody has ordered it: it bears the
    time its supplier announced, not an acknowledgement.
    """
    key, label, category, price, quantity, weeks, follows = purchase
    order = f"cmd-{key}"
    parent = option or "appro"
    note = (
        f"Délai annoncé par le fournisseur à la consultation : {weeks} semaines."
        if option
        else f"AR reçu le {{fin}} — délai {weeks} semaines."
    )
    plan.add(
        Item(
            order,
            f"Commande de {label}",
            parent=parent,
            milestone=True,
            after=links(follows),
            note=note,
            produces=(f"Commande passée ({label})",),
        )
    )
    plan.add(
        Item(
            f"liv-{key}",
            f"Livraison de {label}",
            parent=parent,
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
                    subproject=subproject or ("MEC" if category in MECHANICS else "ELE"),
                    engaged_by=order,
                ),
            ),
        )
    )


def _series(plan: Plan) -> None:
    """Add the first optional tranche: the series of the fleet, in lots."""
    plan.add(
        Item(
            "opt-serie",
            f"Tranche optionnelle 1 — production en série de {UNITS} enregistreurs",
            summary=True,
            package="lot-opt-serie",
        )
    )
    for each in SERIES_PURCHASES:
        add_purchase(plan, each, option="opt-serie")
    plan.add(
        Item(
            "ordo-serie",
            "Ordonnancement de la série",
            parent="opt-serie",
            scope="lancements, approvisionnements et flux",
            produces=("Plan de production",),
            after=links("prr"),
            lines=demodrone.labour("ORDO:120,ING-METH:40"),
        )
    )
    size = LOT_SIZE
    steps = (
        ("mont", "Câblage des cartes", f"MONT-CABL:{26 * size},TECH-INDUS:20", 2, "Cartes montées"),
        (
            "caps",
            "Assemblage des capsules",
            f"MONT-CABL:{14 * size},TECH-ESSAI:{6 * size}",
            2,
            "Capsules fermées",
        ),
        (
            "integ",
            "Intégration des enregistreurs",
            f"MONT-CABL:{16 * size}",
            2,
            "Enregistreurs intégrés",
        ),
        ("rec", "Recette usine", f"TECH-ESSAI:{10 * size},CTRL-ENT:{4 * size}", 1, "PV de recette"),
    )
    previous = "ordo-serie " + " ".join(f"liv-{key}" for key, *_ in SERIES_PURCHASES)
    for lot in range(1, SERIES_LOTS + 1):
        first, last = (lot - 1) * size + 1, lot * size
        key = f"lot{lot}"
        plan.add(
            Item(
                key,
                f"Lot {lot} (enregistreurs {first} à {last})",
                parent="opt-serie",
                summary=True,
                scope=f"montage, intégration et recette d'un lot de {size} enregistreurs",
            )
        )
        before = previous
        for suffix, label, roles, weeks, produced in steps:
            name = f"{key}-{suffix}"
            plan.add(
                Item(
                    name,
                    f"{label} du lot {lot}",
                    parent=key,
                    scope=f"{label.lower()} des enregistreurs {first} à {last}",
                    produces=(f"{produced} du lot {lot}",),
                    after=links(before),
                    days=weeks * WEEK,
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
            f"{half * size + 1} à {UNITS}",
            "seconde",
            f"lot{SERIES_LOTS}-rec",
            "liv-eq",
        ),
    ):
        plan.add(
            Item(
                key,
                f"Livraison des enregistreurs {span}",
                parent="opt-serie",
                milestone=True,
                after=links(follows),
                produces=(f"Enregistreurs de la {half_of} moitié de la flotte livrés",),
                order_item=order_item,
                timeline=True,
            )
        )


def support_lines(year: Support) -> tuple[Line, ...]:
    """Give the lines of a year of support: its steering, its repairs, what they consume."""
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


def _support(plan: Plan) -> None:
    """Add the second optional tranche: the support in service, a lump sum a year."""
    year = support()
    plan.add(
        Item(
            "opt-mco",
            f"Tranche optionnelle 2 — maintien en conditions opérationnelles, {SUPPORT_YEARS} ans",
            summary=True,
            package="lot-opt-mco",
        )
    )
    stock: Purchase = (
        "rmco",
        "stock de rechanges de soutien",
        "ACH-COTS",
        SPARE_PRICE,
        year.stock,
        20,
        f"lot{SERIES_LOTS - 1}-rec",
    )
    add_purchase(plan, stock, option="opt-mco", subproject="SLI")
    previous = "liv-flotte liv-rmco"
    for number in range(1, SUPPORT_YEARS + 1):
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


def firm(plan: Plan) -> Plan:
    """Give the tasks of the firm tranche alone: those of no optional work package."""
    return demohelico.firm(plan)


def tranche(plan: Plan, package: str) -> Plan:
    """Give the tasks of one work package, an optional tranche."""

    def held(key: str) -> str | None:
        item = plan.items[key]
        return held(item.parent) if item.parent is not None else item.package

    return Plan({key: item for key, item in plan.items.items() if held(key) == package})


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
            lines=demodrone.labour(f"{each.role}:30"),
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


def link(plan: Plan, key: str, more: str) -> None:
    """Add predecessors to a task."""
    plan.change(key, after=(*plan.items[key].after, *links(more)))


def unlink(plan: Plan, key: str, less: str) -> None:
    """Take a predecessor from a task."""
    plan.change(key, after=tuple(each for each in plan.items[key].after if each[0] != less))


def set_hours(plan: Plan, key: str, hours: dict[str, int]) -> None:
    """Change the hours of the lines of a task, by role."""
    held = plan.items[key].lines
    lines = tuple(
        Line(
            each.key, each.label, role=each.role, hours=hours[each.role], subproject=each.subproject
        )
        if each.role in hours
        else each
        for each in held
    )
    plan.change(key, lines=lines)


def _remove_group(plan: Plan, group: str) -> None:
    """Remove a group with all it holds."""
    gone = {group}
    for key, item in plan.items.items():
        if item.parent in gone:
            gone.add(key)
    for key in [each for each in plan.items if each in gone]:
        plan.remove(key)


def _reuse_the_board(plan: Plan) -> None:
    """Take the acquisition board of the recorder of the generation before, adapted."""
    for key in ("et-acq", "acq-spec", "acq-just"):
        plan.remove(key)
    _remove_group(plan, "acq-conc")
    plan.add(
        Item(
            "acq-adapt",
            "Adaptation de la carte d'acquisition existante",
            parent="cd-acq",
            scope="écarts entre la carte de l'enregistreur de la génération précédente et le "
            "besoin : bus ajoutés, protections contre la foudre",
            produces=("Dossier d'adaptation de la carte d'acquisition",),
            after=links("pdr"),
            lines=demodrone.labour("ING-CARTE:130,TECH-CAO:60"),
        )
    )
    for key in ("def-ic", "amdec", "cmd-pcb"):
        link(plan, key, "acq-adapt")
    plan.change("val-acq", label="Validation de la carte d'acquisition réutilisée")
    set_hours(plan, "val-acq", {"ING-VALID": 80})
    set_hours(plan, "fpga-conc-acq", {"ING-FPGA": 140})


# The work of the wiring and of the assembly that the third prototype asked for.
_THIRD_PROTOTYPE = {
    "cab-trait": 100,
    "cab-acq": 60,
    "cab-aud": 50,
    "cab-alim": 50,
    "int-meca": 80,
    "torons": 90,
    "caps-q-assem": 105,
}


def _two_prototypes(plan: Plan) -> None:
    """Take from the work what the third prototype asked for, and reuse the user's manual."""
    for key, hours in _THIRD_PROTOTYPE.items():
        set_hours(plan, key, {"MONT-CABL": hours})
    set_hours(plan, "doc-util", {"ING-SOUT": 130})
    set_hours(plan, "form", {"ING-SOUT": 60})


def _offer(*, in_house: bool, reuse: bool, forward: bool, prototypes: int) -> Plan:
    plan = demostation.parse(PLAN.read_text(encoding="utf-8"))
    plan.add(Item("appro", "Approvisionnements", summary=True))
    for each in purchases(prototypes, "pdr" if forward else "cdr"):
        add_purchase(plan, each)
    plan.add(Item("st", "Sous-traitance", summary=True))
    if in_house:
        add_purchase(plan, SURVIVAL_MEANS)
        _subcontract(plan, ENVIRONMENT)
    else:
        _remove_group(plan, "moy-surv")
        _subcontract(plan, SURVIVAL)
        link(plan, "caps-ess-choc", "st-q-pdr")
    if reuse:
        _reuse_the_board(plan)
    if forward:
        unlink(plan, "fai-fab-cartes", "qr")
        link(plan, "fai-fab-cartes", "trr")
    if prototypes < PROTOTYPES_FIRST:
        _two_prototypes(plan)
    # The steering lasts as the firm tranche does: the optional tranches come after it.
    _steered(plan)
    _series(plan)
    _support(plan)
    return plan


def first_offer() -> Plan:
    """Give the plan of the first offer: everything in house, the means of the fire test too."""
    return _offer(in_house=True, reuse=False, forward=False, prototypes=PROTOTYPES_FIRST)


def second_offer() -> Plan:
    """Give the plan of the second offer: the crash survival tests done by the laboratory."""
    return _offer(in_house=False, reuse=False, forward=False, prototypes=PROTOTYPES_FIRST)


def third_offer() -> Plan:
    """Give the plan of the third offer: the acquisition board is one already made."""
    return _offer(in_house=False, reuse=True, forward=False, prototypes=PROTOTYPES_FIRST)


def fourth_offer() -> Plan:
    """Give the plan of the fourth offer: the memory ordered at the PDR, the first article early."""
    return _offer(in_house=False, reuse=True, forward=True, prototypes=PROTOTYPES_FIRST)


def fifth_offer() -> Plan:
    """Give the plan of the last offer, the reference: two prototypes instead of three."""
    return _offer(in_house=False, reuse=True, forward=True, prototypes=PROTOTYPES_LAST)


def record_messages(plan: Plan) -> None:
    """Add what the first amendment orders: the recording of the data link messages."""
    plan.add(
        Item(
            "icd-dlk",
            "Interface de la liaison de données",
            parent="icd",
            scope="messages échangés avec le contrôle aérien, format, horodatage",
            produces=("ICD de la liaison de données",),
            after=links("icd-sol"),
            days=2 * WEEK,
            lines=demodrone.labour("ARCH-SYS:50,ING-IVV:20"),
        )
    )
    plan.add(
        Item(
            "spec-dlk",
            "Spécification de l'enregistrement des messages",
            parent="cp-sys",
            scope="messages de la liaison de données à enregistrer, horodatage, durée",
            produces=("Spécification de l'enregistrement des messages",),
            after=links("icd-avion"),
            days=3 * WEEK,
            lines=demodrone.labour("ING-EXI:80,ARCH-SYS:40"),
        )
    )
    plan.add(
        Item(
            "log-dlk",
            "Conception du composant d'enregistrement des messages",
            parent="cd-log",
            scope="décodage, horodatage et enregistrement des messages de la liaison de données",
            produces=("Conception du composant des messages",),
            after=links("log-arch"),
            lines=demodrone.labour("DEV:150,ARCH-LOG:40"),
        )
    )
    plan.add(
        Item(
            "dev-dlk",
            "Développement de l'enregistrement des messages",
            parent="dev-log",
            summary=True,
            scope="trois lots successifs",
        )
    )
    before = "cdr log-dlk"
    for lot, label, scope, hours, produced in (
        (1, "décodage", "décodage des messages de la liaison de données", 120, "Décodage"),
        (2, "enregistrement", "horodatage et enregistrement", 110, "Enregistrement"),
        (3, "restitution", "restitution dans l'outil de dépouillement", 100, "Composant"),
    ):
        key = f"dev-dlk-lot{lot}"
        plan.add(
            Item(
                key,
                f"Messages, lot {lot} : {label}",
                parent="dev-dlk",
                scope=scope,
                produces=(f"{produced} des messages",),
                after=links(before),
                days=2 * WEEK,
                lines=demodrone.labour(f"DEV:{hours}"),
            )
        )
        before = key
    plan.add(
        Item(
            "val-dlk",
            "Validation de l'enregistrement des messages",
            parent="ivvq-val",
            scope="messages rejoués, relus et restitués par l'outil de dépouillement",
            produces=("Rapport de validation de l'enregistrement des messages",),
            after=links("trr"),
            days=3 * WEEK,
            lines=demodrone.labour("ING-IVV:100"),
        )
    )
    link(plan, "pdr", "spec-dlk")
    link(plan, "cdr", "log-dlk")
    link(plan, "tu", "dev-dlk")
    link(plan, "corr-log", "val-dlk")


def fast_download(plan: Plan) -> None:
    """Add what the second amendment orders: a port that unloads the recorder fast on the ground."""
    plan.add(
        Item(
            "dech-conc",
            "Ajout du port de déchargement rapide à la carte de traitement",
            parent="cd-trait",
            scope="port de déchargement rapide au sol : schéma, routage et justification",
            produces=("Fichiers de fabrication de la carte de traitement, port de déchargement",),
            after=links("trait-just"),
            lines=demodrone.labour("ING-CARTE:130,TECH-CAO:70"),
        )
    )
    plan.add(
        Item(
            "log-dech",
            "Conception du déchargement rapide",
            parent="cd-log",
            scope="protocole de déchargement, contrôle d'accès, intégrité",
            produces=("Conception du déchargement rapide",),
            after=links("dech-conc"),
            days=3 * WEEK,
            lines=demodrone.labour("DEV:110,ING-SSI:30"),
        )
    )
    plan.add(
        Item(
            "dev-dech",
            "Développement du déchargement rapide",
            parent="dev-log",
            scope="déchargement d'un vol complet par le port rapide",
            produces=("Composant de déchargement rapide",),
            after=links("cdr log-dech"),
            lines=demodrone.labour("DEV:170"),
        )
    )
    plan.add(
        Item(
            "dev-sol-lot4",
            "Outil au sol, lot 4 : déchargement rapide",
            parent="dev-sol",
            scope="déchargement par le port rapide et contrôle d'intégrité",
            produces=("Outil de dépouillement, déchargement rapide",),
            after=links("dev-sol-lot3"),
            days=2 * WEEK,
            lines=demodrone.labour("DEV:110"),
        )
    )
    plan.add(
        Item(
            "val-dech",
            "Validation du déchargement rapide",
            parent="ivvq-val",
            scope="déchargement d'un vol complet, durée et intégrité",
            produces=("Rapport de validation du déchargement rapide",),
            after=links("trr"),
            days=2 * WEEK,
            lines=demodrone.labour("ING-IVV:70"),
        )
    )
    link(plan, "def-ic", "dech-conc")
    link(plan, "cdr", "log-dech")
    link(plan, "tu", "dev-dech")
    link(plan, "corr-log", "val-dech")


def second_mock_up(plan: Plan) -> None:
    """Plan the work the failed fire test asks for: a second mock-up, the test done again."""
    add_purchase(plan, SECOND_MOCK_UP)
    plan.add(
        Item(
            "rep-feu",
            "Seconde maquette et nouvel essai de tenue au feu",
            parent="cd-caps",
            summary=True,
            scope="travaux non prévus, après l'échec de l'essai de tenue au feu de la maquette",
        )
    )
    before = "liv-isol"
    for suffix, label, roles, days, scope, produced in (
        (
            "fab",
            "Assemblage de la seconde maquette de la capsule",
            "MONT-CABL:70,TECH-ESSAI:60",
            2 * WEEK,
            "isolant renforcé, coque reprise, instrumentation",
            "Seconde maquette de la capsule",
        ),
        (
            "essai",
            "Nouvel essai de tenue au feu",
            "ING-CALC:70,TECH-ESSAI:50",
            2 * WEEK,
            "flamme à 1 100 °C pendant une heure sur la seconde maquette",
            "Résultats du nouvel essai de tenue au feu",
        ),
        (
            "dep",
            "Dépouillement et relecture après le nouvel essai",
            "ING-CALC:40,ING-CARTE:30",
            WEEK,
            "température de la mémoire, relecture des données",
            "Rapport du nouvel essai de tenue au feu",
        ),
    ):
        key = f"rep-feu-{suffix}"
        plan.add(
            Item(
                key,
                label,
                parent="rep-feu",
                scope=scope,
                produces=(produced,),
                after=links(before),
                days=days,
                lines=demodrone.labour(roles),
            )
        )
        before = key
    plan.add(
        Item(
            "st-q-feu2",
            f"Essai complémentaire de tenue au feu — {SUPPLIER}",
            parent="st-q",
            milestone=True,
            after=links("rep-feu-essai"),
            produces=(f"Essai complémentaire ({SUPPLIER})",),
            lines=(
                Line(
                    "l1",
                    "Essai complémentaire de tenue au feu, hors contrat",
                    category="ST-QUAL",
                    amount=SECOND_FIRE_TEST,
                    delay=45,
                    subproject="SYS",
                ),
            ),
        )
    )
    # The definition is frozen on the second test, and the project lasts a quarter more.
    plan.change("caps-synth", after=links("rep-feu-dep"))
    extend_steering(plan, 2)


__all__ = [
    "LOT_SIZE",
    "OPTIONS",
    "ORDER_ITEMS",
    "PACKAGES",
    "QUARTER",
    "SERIES_LOTS",
    "SERIES_PURCHASES",
    "SUPPORT_YEARS",
    "SURVIVAL",
    "extend_steering",
    "fast_download",
    "fifth_offer",
    "firm",
    "first_offer",
    "fourth_offer",
    "link",
    "quarters",
    "record_messages",
    "second_mock_up",
    "second_offer",
    "set_hours",
    "support",
    "support_lines",
    "third_offer",
    "tranche",
    "unlink",
]
