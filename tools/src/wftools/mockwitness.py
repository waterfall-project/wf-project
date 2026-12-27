# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The witness project the examples of the contract describe, said once (#287).

PRJ-001, « Modernisation du poste de commande », at one instant, today: its chronology, the
identifiers of its nodes, in the families of ``mockids``, the roles its lines employ and their
calendars, and the readable core of its structure — the tasks and the lines whose identifiers and
figures are fixed, which the structure of a thousand tasks carries before the tasks it
draws, linked to them (``mockstructure``, EP-02/L27, #376). The other examples of the contract
are read from this: another reading of the same state, an earlier instant of the same chronology,
the immediate sequel of a write made today, or a counterfactual variant declared as such.

What the reference data says — the roles, the calendars — is read from its fixtures, written by
hand (``resource_roles``, ``calendars``): this module names what the witness employs, never copies.
"""

import json
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, time
from decimal import ROUND_HALF_UP, Decimal
from typing import TYPE_CHECKING, Any

from wftools import REPOSITORY
from wftools.mockcalendar import FINISH_TO_START, START_TO_START, Calendar
from wftools.mockids import LINEAGES, NODES, identifier, universe

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable
    from pathlib import Path

    from wftools.mockstructure import JsonObject

FIXTURES = REPOSITORY / "fixtures" / "api"
"""Where the examples of the contract live, those of the universe by their name."""

APART = FIXTURES / "activities"
"""Where the examples of the set apart of the activities live (EP-43, US-4150/L1): two activities,
their rates and a project, outside the witness, which declares no activity. A check of what the
witness holds reads the examples outside it."""


def of_witness(path: Path) -> bool:
    """Tell an example of the universe the witness describes, not of the set apart."""
    return APART not in path.parents


def fixture(name: str) -> Any:
    """Return the value of an example of the universe, from its fixture."""
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))["value"]


def actor_ref(user: JsonObject) -> JsonObject:
    """Return an account of the universe as the author of a write names it (`ActorRef`).

    Its avatar is the one its own reading gives, so that no example gives two to one account
    (US-5490).
    """
    return {
        "kind": "user",
        "user_id": user["user_id"],
        "display_name": f"{user['first_name']} {user['last_name']}",
        "has_avatar": user["has_avatar"],
        "avatar_version": user["avatar_version"],
    }


FIRST_WRITE = (
    next(each["lock_version"] for each in fixture("structures") if each["kind"] == "main") + 1
)
"""The counter the first write leaves on the main structure: one past the counter `structures`
reads, which the loader of the witness advanced by each of its writes (US-2650/L1)."""


def by_identifier(name: str, key: str) -> list[Any]:
    """Return the objects of a list of the reference, in the order of their identifier.

    The list itself comes in the order a reading without sort gives — by label or by code —; what
    is drawn from it — a breakdown by nature, a workload by role — keeps the order of the
    identifiers, which no relabelling moves.
    """
    return sorted(fixture(name)["items"], key=lambda entry: str(entry[key]))


# --- Today and the chronology -----------------------------------------------------------------

TODAY = datetime(2026, 6, 3, 14, 5, tzinfo=UTC)
"""The instant every first example describes (decision of the user of 2026-10-05)."""

SCHEDULED_AT = TODAY
"""When the dates of a structure the witness reads in progress were last computed, which every
reading of its nodes says (`NodeListMeta.scheduled_at`, #1404): the fake back dates a structure
as it reads it, today, and no write of the witness comes after. A marked revision says the instant
of its marking instead (``mockhistory.REVISIONS``), after which nothing redates it."""


@dataclass(frozen=True, slots=True)
class Event:
    """A dated event of the life of the witness project, in universal time.

    Its hour is the one the examples write it at — the audit of what it creates or changes, the
    transition it makes —, midnight for an event no example dates to the hour.
    """

    on: date
    what: str
    at: time = time(0, 0)

    @property
    def instant(self) -> datetime:
        """Return the instant of the event, as an audit or a transition carries it."""
        return datetime.combine(self.on, self.at, UTC)


INSTALLED = Event(date(2025, 9, 1), "Installation, référentiel et comptes", time(9, 0))
CREATED = Event(date(2025, 10, 6), "PRJ-001 créé, à l'état Créé", time(9, 0))
OFFER_OPENED = Event(
    date(2025, 11, 3), "Ouverture de l'offre 100, passage en Chiffrage", time(8, 30)
)
OFFER_MARKED = Event(date(2025, 12, 15), "Offre v1.0 marquée", time(16, 0))
OFFER_YEAR = OFFER_MARKED.on.year
"""The reference year of the offer, marked in December 2025: its lines are priced at the rates of
that year, and the lines the amendment 1 did not designate keep the budget it fixed so (#467)."""
RISKS_IDENTIFIED = Event(
    date(2026, 1, 12),
    "Risque 751 identifié, le premier des trois ; sa déclaration ouvre la révision 101",
    time(10, 0),
)
RATES_UPDATED = Event(
    date(2026, 1, 12),
    "Mise à jour des taux de 2026 acceptée depuis la révision 101 en cours",
    time(10, 15),
)
"""The revision 101, created by an entry of a risk, took the rates of the offer projected to 2026;
the update, still proposed from the revision in progress, was accepted a quarter of an hour after
(WF-REV-0060, C-362; ``rate_update_applied``)."""
RISK_752_IDENTIFIED = Event(date(2026, 1, 12), "Risque 752 identifié", time(10, 30))
RISK_753_IDENTIFIED = Event(date(2026, 1, 12), "Risque 753 identifié", time(11, 0))
"""The risks 752 and 753, identified after 751 the same morning, each declared at its own instant,
the update of the rates between the first two (``mockwitnessrisks``; US-2650/L1)."""
AMENDMENT_1_OPENED = Event(
    date(2026, 1, 12),
    "Avenant 1 « extension du poste » ouvert et saisi dans la révision 101",
    time(11, 30),
)
AMENDMENT_2_OPENED = Event(
    date(2026, 1, 12),
    "Avenant 2 « reprise des essais » ouvert dans la révision 101",
    time(11, 45),
)
"""The two amendments, opened in the revision 101 the day the risks opened it, once the three risks
were identified and the rates updated: what separates the offer from the reference is entered in
the amendment 1, which nothing written in the main structure puts out of date before its merge; the
amendment 2 is opened after it and coexists with it (``amendment_created``; US-2650/L1). No example
dates their opening."""
ORDER_RECEIVED = Event(
    date(2026, 1, 15),
    "Commande reçue ; l'offre 100 désignée référence, passage En cours",
    time(11, 0),
)
AMENDMENT_MERGED = Event(
    date(2026, 2, 1),
    "Avenant 1 fusionné ; la révision 101 « Référence » marquée, référence",
    time(9, 0),
)
RISK_751_REVIEWED = Event(
    date(2026, 2, 2),
    "Réexamen de 751 : gravité portée à 1 250 000 ; la saisie ouvre la révision courante 102 ; "
    "753 écarté",
    time(9, 0),
)
RISK_753_DISMISSED = Event(date(2026, 2, 2), "Risque 753 écarté", time(14, 0))
"""The unavailability of the automation engineer dismissed in the afternoon of the review of 751,
its provision line withdrawn from the revision 102 (WF-RIS-0020)."""
RISK_752_OCCURRED = Event(
    date(2026, 2, 20),
    "Survenance de 752 : son devis propre fusionné dans la révision en cours, 102, la référence "
    "101 inchangée",
    time(16, 0),
)
STUDIES_STARTED = Event(date(2026, 3, 2), "Réexamen de 751 à 40 % ; début des études", time(9, 15))
AMENDMENT_2_REBASED = Event(
    date(2026, 6, 3),
    "Avenant 2 mis à jour depuis la structure principale, puis saisi dans la révision 102",
    time(9, 0),
)
"""The amendment 2, taken over out of date by the revision 102, updated from its main structure
after the last write of it, then its trials of the wiring resumed entered: up to date today, and
the main structure has received nothing since (``structures``, #4034; US-2650/L1)."""
PLANNING_START = STUDIES_STARTED.on
"""The planning start of the main structure and of the differentials of the witness, which
`structures` lists (`CostStructure.planning_start_on`): a task in automatic mode without a
predecessor starts on it (WF-PLA-0020), the studies first."""
COST_IMPORTS = tuple(
    Event(day, "Import de coûts réels", at)
    for day, at in (
        (date(2026, 4, 3), time(8, 30)),
        (date(2026, 5, 4), time(8, 30)),
        (date(2026, 5, 6), time(14, 0)),
        (date(2026, 5, 11), time(9, 0)),
        (date(2026, 6, 3), time(8, 30)),
    )
)
RECEPTION_EXCLUDED = Event(date(2026, 4, 6), "Exclusion de la réception du client", time(9, 15))
"""The line of the reception of the customer, imported on 3 April, is excluded from the tracked
scope three days later (WF-CRE-0030): the event of the exclusion, which the loader of the costs
writes (EP-09, « Le chargeur du témoin »)."""
PLANNING_IMPORT_ABANDONED = Event(date(2026, 5, 20), "Import de planning, abandonné")
APRIL_EXTRACTION_REPLAYED = Event(
    date(2026, 6, 2), "Extraction d'avril rejouée et analysée ; expirée le lendemain", time(9, 1)
)
ESTIMATE_IMPORT_ANALYSED = Event(
    date(2026, 6, 3), "Import du devis analysé, applicable jusqu'au lendemain", time(8, 41)
)
"""The estimate imported this morning is still applicable today, an import analysed expiring a
day after its analysis (WF-ARC-0100): the frame of #287 analysed it on 1 June, which would have
let it expire before today (EP-02/L25)."""

CHRONOLOGY = tuple(
    sorted(
        (
            INSTALLED,
            CREATED,
            OFFER_OPENED,
            OFFER_MARKED,
            RISKS_IDENTIFIED,
            RATES_UPDATED,
            RISK_752_IDENTIFIED,
            RISK_753_IDENTIFIED,
            AMENDMENT_1_OPENED,
            AMENDMENT_2_OPENED,
            ORDER_RECEIVED,
            AMENDMENT_MERGED,
            RISK_751_REVIEWED,
            RISK_753_DISMISSED,
            RISK_752_OCCURRED,
            STUDIES_STARTED,
            AMENDMENT_2_REBASED,
            *COST_IMPORTS,
            RECEPTION_EXCLUDED,
            PLANNING_IMPORT_ABANDONED,
            ESTIMATE_IMPORT_ANALYSED,
            APRIL_EXTRACTION_REPLAYED,
        ),
        key=lambda event: event.instant,
    )
)
"""The events up to today, in their order; what follows today is the sequel of a write."""

# --- The nodes and their lineages ------------------------------------------------------------

GENERATED = 1_000_000
"""Where the numbers of the generated nodes start: the row r of the structure as described is
GENERATED + r, the identifier r of the family of the generated nodes and the lineage r of theirs,
numbered once: a write that adds or removes a row leaves every identifier as it was."""


def node_id(number: int) -> str:
    """Return the identifier of a node of the structure: 5nn for the core, generated otherwise."""
    if number < GENERATED:
        return universe(number)
    return identifier(NODES, number - GENERATED)


def lineage_id(number: int) -> str:
    """Return the identifier of the lineage of a node: 6nn for the node 5nn of the core."""
    if number < GENERATED:
        return universe(number + LINEAGE_OFFSET)
    return identifier(LINEAGES, number - GENERATED)


LINEAGE_OFFSET = 100
"""What separates the lineage of a node of the core from its node: 5nn is of the lineage 6nn."""


# --- The roles, their calendars ---------------------------------------------------------------

ENGINEER = universe(451)
COMMISSIONING_TECHNICIAN = universe(452)
CABLE_FITTER = universe(454)
"""The active roles of the witness (``resource_roles``): the electrical engineer and the
commissioning technician, whom its lines employ, on the standard week; and the cable fitter, on
the week of four days of ten hours, whom no line employs today — the write of the estimate that
gives him the wiring on site redates its task (EP-02/L22, ``mockwrites``)."""

STANDARD_WEEK = universe(481)
FOUR_DAY_WEEK = universe(482)


WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
"""The days of `WeeklyHours`, Monday first, as a calendar counts its week (``Calendar.week``)."""


def calendars() -> dict[str, Calendar]:
    """Return the active calendars of the installation, by identifier (``calendars``)."""
    return {
        entry["calendar_id"]: Calendar(
            entry["calendar_id"], tuple(Decimal(entry["weekly_hours"][day]) for day in WEEKDAYS)
        )
        for entry in fixture("calendars")["items"]
    }


def default_calendar() -> Calendar:
    """Return the calendar of a task without labour lines (WF-REF-0120)."""
    [default] = [entry for entry in fixture("calendars")["items"] if entry["is_default"]]
    return calendars()[default["calendar_id"]]


def role_calendars() -> dict[str, Calendar]:
    """Return the calendar of each active role, by identifier of the role (WF-PLA-0010)."""
    known = calendars()
    return {
        role["resource_role_id"]: known[role["calendar_id"]]
        for role in fixture("resource_roles")["items"]
        if role["is_active"]
    }


# --- The readable core of the structure -------------------------------------------------------

DELIVERY_DELAY_RISK = 752
"""The risk of the delay of the cabinets, occurred on 20 February, whose own estimate the core bears
merged (``mockwitnessrisks.DELIVERY_DELAY``): its nodes bear it (`Node.origin_risk_id`, #1761)."""

RISK_SCALE = 1000
"""The scale of the risks 751 and 753 to the structure of a thousand tasks: their figures of the
core, a thousand times (decision 4 of the frame of #287, option (a) of the author of 2026-10-07,
EP-14/L45b). Their severity is a share of the reference budget of the whole structure, which the
matrix reads (WF-RIS-0040): at the figures of the core, every risk would fall to its first level of
severity. The risk 752 keeps the figures of its Vérif (WF-RIS-0060)."""

REFERENCE_PROVISION_751 = Decimal("250.00") * RISK_SCALE
"""The provision of the risk 751 when the reference 101 was marked, on 1 February 2026: its
severity of 1,000,000 at 25 % (``risk_reviews``), before its review raised it to 1,250,000 at
40 %. The reserve for risks of the reference counts it (WF-RIS-0050); the line of provision is
budgeted so."""

PAYMENT_DELAY = 30
"""The payment delay of the subcontracting and of the terminal blocks, in days: paid a month
after their work (WF-IND-0100); the other lines, labour and provision included, have a delay of
nought, paid as they are worked (WF-DEV-0020)."""

SUBPROJECT_CONTROL = universe(801)
SUBPROJECT_TESTS = universe(802)
"""The subprojects of the witness: the control station, and the tests and commissioning, which no
line of the core bears (``subprojects``)."""
SUBCONTRACTING = universe(401)
ELECTRICAL_ENGINEERING = universe(402)
EQUIPMENT = universe(403)
PROVISIONS = universe(404)
COMMISSIONING = universe(405)


@dataclass(frozen=True, slots=True)
class Link:
    """A link of a task of the core to its predecessor, by the predecessor's number."""

    predecessor: int
    link_type: str = FINISH_TO_START
    lag: int = 0
    unit: str = "d"


@dataclass(frozen=True, slots=True)
class Line:
    """A line of the core: its node is its number, 5nn, its lineage 6nn.

    A labour line has its hours and its role, at the one rate of its category for the reference
    year of its revision; another its quantity, a decimal, and its unit disbursement. Its budget is
    its amount, but where the reference gives another: nothing for a line merged by an occurrence
    (WF-RIS-0060) or added after the reference (WF-DEV-0020); for a provision, the one the reference
    knew, counted to the reserve, never to the budget (WF-RIS-0050); the offer's for a line the
    amendment 1 did not designate (#467). Its payment delay, nought unless said (WF-IND-0100).
    ``origin_risk``, the risk whose occurrence merged it (`Node.origin_risk_id`, #1761).
    ``reason``, the reason sent with its last re-estimate (`EstimateLineFacet.remaining_reason`,
    #2420), none unless said. ``offer_unit``, the unit disbursement the offer gave a line the
    revisions of 2026 took up from it, projected onto 2026 (``from_offer``, US-4060).
    """

    number: int
    label: str
    category: str
    hours: Decimal | None = None
    role: str | None = None
    unit: Decimal | None = None
    subproject: str | None = None
    budgeted: Decimal | None = None
    is_provision: bool = False
    payment_delay_days: int = 0
    quantity: Decimal = Decimal(1)
    origin_risk: int | None = None
    reason: str | None = None
    offer_unit: Decimal | None = None


INFLATION_RATE = Decimal("0.03")
"""The inflation rate of the witness project (project.json), which projects an amount on the
year its line is consumed (WF-DEV-0040), and the disbursements of the offer onto 2026."""


def from_offer(line: Line) -> Line:
    """Return a line of the offer as the revisions of 2026 take it up (WF-REV-0060, US-4060).

    The revision 101, opened in 2026 on the offer 100 of 2025, projects the unit disbursement of
    every line it copies but labour and provision, by the inflation rate of the project, one year,
    rounded to the cent as a rate kept is (``projected_rate``); the 102, opened the same year on
    the 101, takes it up as it is. The unit of the offer is kept (``offer_unit``), which the offer
    reads (``mockhistory.offer``); the budget the offer fixed does not move.
    """
    if line.unit is None or line.hours is not None or line.is_provision:
        return line
    return replace(line, unit=projected_unit(line.unit), offer_unit=line.unit)


def projected_unit(unit: Decimal) -> Decimal:
    """Return a unit disbursement of the offer projected onto 2026, rounded to the cent."""
    projected = unit * (1 + INFLATION_RATE) ** (RISKS_IDENTIFIED.on.year - OFFER_YEAR)
    return projected.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True, slots=True)
class Task:
    """A task of the core: its node is its number, 5nn, its lineage 6nn.

    Its duration, ``days``, is a count of ``unit``, not of days: days of work of eight hours
    unless a write gives it another unit of work, kept as entered — two weeks are ``days=2,
    unit="w"`` —, as its links' lags are in their units, both converted into hours by
    ``mockcalendar.to_hours`` (WF-PLA-0160); its lines and its subordinates. The progress of a
    task in automatic mode is read from its dates at TODAY; a task in manual mode carries the
    dates its user entered, and the progress its user declared — a gesture of the Kanban, on the
    day ``declared_on`` says, or on its dates' day without it. A task may bear a lot or a post
    of the work breakdown, never both (WF-PLA-0130, WF-PLA-0170). A write may give it a
    description, and its inscriptions — the timelines, and ``MILESTONE_TRACKING`` for the
    time/time tracking —, which are otherwise those ``INSCRIBED`` and ``TRACKED`` say. The
    occurrence of a risk sets ``origin_risk`` on each task and line it merges, which a copy, a move
    and an import keep, and a creation leaves none (`Node.origin_risk_id`, WF-RIS-0060, #1761).
    A milestone in manual mode is ``at_day_start`` when its date was entered (US-5340); one put in
    that mode at the date computed keeps its instant, the end of its day.
    """

    number: int
    label: str
    days: int = 0
    unit: str = "d"
    is_milestone: bool = False
    links: tuple[Link, ...] = ()
    lines: tuple[Line, ...] = ()
    children: tuple[Task, ...] = ()
    manual: tuple[date, date] | None = None
    at_day_start: bool = False
    progress: str | None = None
    declared_on: date | None = None
    bears: WorkPackage | OrderItem | None = None
    description: str | None = None
    inscriptions: tuple[str, ...] | None = None
    origin_risk: int | None = None


MILESTONE_TRACKING = "milestone_tracking"
"""The inscription of a milestone to the time/time tracking, among those of a task (WF-PLA-0060)."""


@dataclass(frozen=True, slots=True)
class OrderItem:
    """A post of a lot of the work breakdown (`OrderItem`), and its deliverables."""

    identifier: str
    label: str
    deliverables: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class WorkPackage:
    """A lot of the work breakdown (`WorkPackage`), its first level, and its posts (C-350)."""

    identifier: str
    label: str
    order_items: tuple[OrderItem, ...] = ()


class N:
    """The numbers of the nodes of the core, said once — the node 5nn, its lineage 6nn.

    Every module names the core by this table, never by its digits, so that it is renumbered in
    one place alone (#376, revue d'EP-02/L24). From 531 to 534, the nodes of the own estimate of
    the risk 751, its structure 204, which no other structure bears (``REWORK_ESTIMATE``, US-0680);
    from 535 to 539, those of the own estimate of the risk 752, its structure 205 as the reference
    101 froze it, which its occurrence merged as the nodes 541 to 545 (``mockreview``, #1788).
    From 591, the nodes the amendment 2 adds, which the
    main structure does not bear (``mockamendment``, #791); the differential renders the node of
    number 5nn as 12nn, its identifier of its own (``mockamendment.own_id``, #421). The nodes 578
    and 579, those the own estimate of the risk 751 adds once read as a differential of the main
    structure, which renders the node of number 5nn as 20nn (``mockownestimate``, US-3070/L2).
    """

    STUDIES = 521
    DETAILED_STUDIES = 522
    DESKS = 523
    DESIGN_REVIEW = 524
    STUDIES_RECEIVED = 525
    DESIGN_FILE = 526
    STUDIES_LINE = 527
    REWORK_DIAGNOSIS = 531
    REWORK_DIAGNOSIS_LINE = 532
    REWIRING = 533
    REWIRING_LINE = 534
    MERGED = 541
    REMINDER = 542
    REMINDER_LINE = 543
    TRANSPORT = 544
    TRANSPORT_LINE = 545
    CONTROL_STATION = 551
    WIRING = 552
    LABOUR = 553
    BLOCKS = 554
    PROVISION = 555
    FACTORY_ACCEPTANCE = 556
    REFERENCE_PROVISION_752 = 557
    INSTALLATION = 561
    MOUNTING = 562
    WIRING_ON_SITE = 563
    TESTS_LINE = 564
    COMMISSIONING = 565
    COMMISSIONING_LINE = 566
    REFERENCE_PROVISION_753 = 567
    SITE_TRIALS = 568
    SITE_TRIALS_LINE = 569
    CABINETS_REWORK = 578
    CABINETS_REWORK_LINE = 579
    SITE_TESTS = 591
    TESTS_RESUMED = 592
    TESTS_RESUMED_LINE = 593


FIRST_ITEM = OrderItem(
    universe(712),
    "Poste 1.1",
    ((universe(713), "Procès-verbal de réception usine des armoires"),),
)
"""The one post of the witness, which no task bears today (WF-PLA-0130), and its deliverable."""

FIRST_LOT = WorkPackage(universe(711), "Lot 1", (FIRST_ITEM,))
"""The one lot of the witness, which the summary « Poste de commande » bears (WF-PLA-0130),
and whose total the estimate presents (`estimate_indicators_breakdown`, WF-DEV-0060)."""

WORK_BREAKDOWN = (FIRST_LOT,)
"""The work breakdown of the witness, as its order was entered (WF-PRJ-0020)."""

CREATED_PROJECT = (universe(3), "Rénovation du poste de livraison")
"""The project created today, its order not entered (``project_created``): its work breakdown is
the one by default, and the revision opened after it has no task (EP-14/L42k)."""

DEFAULT_BREAKDOWN = (
    WorkPackage(
        universe(714),
        CREATED_PROJECT[1],
        (OrderItem(universe(715), CREATED_PROJECT[1]),),
    ),
)
"""The work breakdown of a project whose order was not entered: « en son absence, le lotissement
vaut un lot et un poste qui portent le libellé du projet, sans livrable » (WF-PRJ-0020) — that of
the project created today."""

SECOND_ITEM = OrderItem(
    universe(716),
    "Poste 1.2",
    ((universe(717), "Procès-verbal de mise en service"),),
)
"""A post entered today in the one lot of the witness, after « Poste 1.1 », with its deliverable
(`work_breakdown_saved`, `setWorkBreakdown`, EP-14/L42k): no task bears it."""

SAVED_BREAKDOWN = (WorkPackage(FIRST_LOT.identifier, FIRST_LOT.label, (FIRST_ITEM, SECOND_ITEM)),)
"""The work breakdown of the witness once that post is entered (WF-PRJ-0020)."""

STEERING = universe(1000)
CUSTOMER = universe(1001)
TIMELINES = ((STEERING, "Comité de pilotage"), (CUSTOMER, "Revue client"))
"""The named timelines of the witness (WF-PLA-0140): the steering committee follows the studies,
their reception, the factory acceptance and the commissioning; the customer, the two receptions."""

CREATED_TIMELINE = (universe(1002), "Réunion de chantier")
"""The timeline created today, with no task inscribed yet (`timeline_created`, `createTimeline`,
WF-PLA-0140, EP-14/L42k)."""

INSCRIBED: dict[int, tuple[str, ...]] = {
    N.STUDIES: (STEERING,),
    N.STUDIES_RECEIVED: (STEERING, CUSTOMER),
    N.FACTORY_ACCEPTANCE: (STEERING, CUSTOMER),
    N.COMMISSIONING: (STEERING,),
}
"""The tasks of the core inscribed to each timeline, by their number (WF-PLA-0060)."""

TRACKED = (N.STUDIES_RECEIVED, N.FACTORY_ACCEPTANCE)
"""The milestones of the core inscribed to the time/time tracking, those ``milestone_tracking``
follows (WF-PLA-0060, WF-IND-0090)."""


OFFER_BUDGETS = {
    N.STUDIES_LINE: Decimal("103000.00"),
    N.BLOCKS: Decimal("1271.5968"),
    N.WIRING_ON_SITE: Decimal("9702.60"),
    N.COMMISSIONING_LINE: Decimal("6056.40"),
}
"""The budgets the offer fixed to the lines of the core the amendment 1 did not designate, as a
revision of 2026 keeps them: the detailed studies, 100,000.00, the terminal blocks, 1,234.56, the
wiring on site, 120 hours at the rate of 2025, 78.50 — 9,420.00 —, and the commissioning, 80 hours
at 73.50 — 5,880.00 —, each carried from 2025 to 2026 at the 3 % of the witness, unrounded, as
``mockstructure.offer_budget`` carries those of the lines drawn: projected from 2026 by the
revisions that keep them, they are the offer's budgeted amounts to the cent, the offer projecting
from its own reference year, 2025 (#1628). They keep them, the merge changing the budgets of the
lines it designates alone (WF-REV-0050, #467), their amounts at the rates of 2026 (WF-DEV-0020)."""

BLOCKS_OFFER_UNIT = Decimal("1234.56")
BLOCKS_UNIT = projected_unit(BLOCKS_OFFER_UNIT)
"""The unit disbursement of the terminal blocks in the offer, 1,234.56, and in the revisions of
2026, which projected it, 1,271.60 (``from_offer``, US-4060)."""

STUDIES = Task(
    N.STUDIES,
    "Études",
    children=(
        Task(
            N.DETAILED_STUDIES,
            "Études de détail",
            days=30,
            lines=(
                from_offer(
                    Line(
                        N.STUDIES_LINE,
                        "Ingénierie de détail",
                        SUBCONTRACTING,
                        unit=Decimal("100000.00"),
                        payment_delay_days=PAYMENT_DELAY,
                        budgeted=OFFER_BUDGETS[N.STUDIES_LINE],
                    )
                ),
            ),
        ),
        Task(
            N.DESKS,
            "Pupitres opérateurs",
            days=40,
            manual=(date(2026, 3, 2), date(2026, 4, 24)),
            progress="started",
        ),
        Task(N.DESIGN_REVIEW, "Revue de conception", days=10, links=(Link(N.DETAILED_STUDIES),)),
        Task(
            N.STUDIES_RECEIVED,
            "Réception des études",
            is_milestone=True,
            links=(Link(N.DESIGN_REVIEW), Link(N.DESKS, START_TO_START, 1, "w")),
            # Nothing completes by itself (WF-RAE-0030): the reception was declared on its day.
            progress="completed",
        ),
        Task(
            N.DESIGN_FILE,
            "Dossier de conception",
            days=5,
            links=(Link(N.DETAILED_STUDIES, lag=-2),),
        ),
    ),
)
"""The studies: the detailed studies, finished before today; the operator desks, in manual
mode, started and past their finish; the design review after them, the reception of the studies
at its end, also a week after the desks started; and the design file, two days before the
detailed studies finish, with float (WF-PLA-0030, WF-PLA-0080, WF-PLA-0100)."""

CONTROL_STATION = Task(
    N.CONTROL_STATION,
    "Poste de commande",
    bears=FIRST_LOT,
    children=(
        Task(
            N.WIRING,
            "Câblage des armoires",
            days=42,
            links=(Link(N.STUDIES_RECEIVED, lag=1, unit="w"),),
            lines=(
                Line(
                    N.LABOUR,
                    "Raccordement des borniers",
                    ELECTRICAL_ENGINEERING,
                    hours=Decimal("12.5"),
                    role=ENGINEER,
                    subproject=SUBPROJECT_CONTROL,
                ),
                from_offer(
                    Line(
                        N.BLOCKS,
                        "Borniers",
                        EQUIPMENT,
                        unit=BLOCKS_OFFER_UNIT,
                        subproject=SUBPROJECT_CONTROL,
                        payment_delay_days=PAYMENT_DELAY,
                        budgeted=OFFER_BUDGETS[N.BLOCKS],
                    )
                ),
                Line(
                    N.PROVISION,
                    "Provision — Risque de reprise du câblage",
                    PROVISIONS,
                    unit=Decimal("500.00") * RISK_SCALE,
                    budgeted=REFERENCE_PROVISION_751,
                    is_provision=True,
                ),
            ),
        ),
        Task(N.FACTORY_ACCEPTANCE, "Réception usine", is_milestone=True, links=(Link(N.WIRING),)),
        Task(
            N.MERGED,
            "Retard de livraison des armoires",
            origin_risk=DELIVERY_DELAY_RISK,
            children=(
                Task(
                    N.REMINDER,
                    "Relance du fournisseur",
                    days=5,
                    manual=(date(2026, 5, 4), date(2026, 5, 8)),
                    lines=(
                        Line(
                            N.REMINDER_LINE,
                            "Frais de relance",
                            EQUIPMENT,
                            unit=Decimal("120.00"),
                            budgeted=Decimal(0),
                            origin_risk=DELIVERY_DELAY_RISK,
                        ),
                    ),
                    origin_risk=DELIVERY_DELAY_RISK,
                ),
                Task(
                    N.TRANSPORT,
                    "Transport exceptionnel",
                    days=5,
                    links=(Link(N.REMINDER),),
                    lines=(
                        Line(
                            N.TRANSPORT_LINE,
                            "Affrètement",
                            EQUIPMENT,
                            unit=Decimal("80.00"),
                            budgeted=Decimal(0),
                            origin_risk=DELIVERY_DELAY_RISK,
                        ),
                    ),
                    origin_risk=DELIVERY_DELAY_RISK,
                ),
            ),
        ),
    ),
)
"""The summary of the control station, which bears the lot 1: the wiring of the cabinets a week
after the reception of the studies, 12.5 hours at 80.00 — 1,000.00 —, terminal blocks at 1,271.60
— the 1,234.56 of the offer projected onto 2026 (``from_offer``) — and the provision of 500,000 of
the risk 751, at the scale of the structure, budgeted at the 250,000 the reference knew; the own
estimate of the risk 752, whose provision the control station bore, merged into the current
revision by its occurrence: its one root, the delay of the cabinets, placed with its subordinates
last under the task that bore the provision, after the factory acceptance, which stands at the end
of the wiring — its lines of 120 and 80 budgeted nothing, the reminder, without a predecessor in the
own estimate, in manual mode at the dates it had there —, each of its nodes bearing the risk it
comes from (WF-RIS-0060; H-03, #1788, #1761)."""

INSTALLATION = Task(
    N.INSTALLATION,
    "Installation sur site",
    children=(
        Task(
            N.MOUNTING,
            "Montage des armoires sur site",
            days=123,
            links=(Link(N.FACTORY_ACCEPTANCE),),
            lines=(
                Line(
                    N.WIRING_ON_SITE,
                    "Câblage sur site",
                    ELECTRICAL_ENGINEERING,
                    hours=Decimal(120),
                    role=ENGINEER,
                    subproject=SUBPROJECT_CONTROL,
                    budgeted=OFFER_BUDGETS[N.WIRING_ON_SITE],
                ),
                Line(
                    N.TESTS_LINE,
                    "Assistance aux essais de câblage",
                    COMMISSIONING,
                    hours=Decimal(40),
                    role=COMMISSIONING_TECHNICIAN,
                    subproject=SUBPROJECT_CONTROL,
                ),
            ),
        ),
        Task(
            N.COMMISSIONING,
            "Mise en service",
            days=10,
            links=(Link(N.MOUNTING),),
            lines=(
                Line(
                    N.COMMISSIONING_LINE,
                    "Mise en service sur site",
                    COMMISSIONING,
                    hours=Decimal(80),
                    role=COMMISSIONING_TECHNICIAN,
                    subproject=SUBPROJECT_CONTROL,
                    budgeted=OFFER_BUDGETS[N.COMMISSIONING_LINE],
                ),
            ),
        ),
    ),
)
"""The installation on site, after the factory acceptance: the cabinets mounted on site from
1 July to 18 December 2026, wired by the electrical engineer and tested with the commissioning
technician, both on the standard week, budgeted as the offer did (#467); and the commissioning,
which follows, into January 2027, its line consumed in 2026, the year it starts (WF-DEV-0040). The
wiring on site given to the cable fitter, on the week of four days, puts the mounting on the days
both its roles work, four of eight hours (WF-PLA-0010): it finishes in 2027, and the
commissioning starts and is consumed there (EP-02/L22)."""

CORE = (STUDIES, CONTROL_STATION, INSTALLATION)
"""The readable core, the first roots of the structure, its rows its first rows (#376)."""

REWORK_ESTIMATE = (
    Task(
        N.REWORK_DIAGNOSIS,
        "Diagnostic des défauts de câblage",
        days=5,
        manual=(date(2026, 7, 1), date(2026, 7, 7)),
        lines=(
            Line(
                N.REWORK_DIAGNOSIS_LINE,
                "Recherche des défauts par le câbleur",
                SUBCONTRACTING,
                unit=Decimal("250.00") * RISK_SCALE,
                payment_delay_days=PAYMENT_DELAY,
            ),
        ),
    ),
    Task(
        N.REWIRING,
        "Reprise du câblage des armoires",
        days=15,
        links=(Link(N.REWORK_DIAGNOSIS),),
        lines=(
            Line(
                N.REWIRING_LINE,
                "Recâblage des armoires",
                SUBCONTRACTING,
                unit=Decimal("1000.00") * RISK_SCALE,
                payment_delay_days=PAYMENT_DELAY,
            ),
        ),
    ),
)
"""The own estimate of the risk 751, the rework of the wiring, its structure 204 in the current
revision (WF-RIS-0030, US-0680): the diagnosis of the faults, entered in manual mode from 1 to
7 July 2026, after the wiring of the cabinets is due to finish, and the rework of the wiring after
it, both subcontracted, 250,000 and 1,000,000 at the scale of the structure — 1,250,000, the
severity its review of 2 February retained (``mockwitnessrisks``, WF-RIS-0010). Its tasks bear no
lot, no post and no inscription: those are the main structure's alone (WF-PLA-0170)."""

STUDIES_RECEIVED, STUDIES_LINE = N.STUDIES_RECEIVED, N.STUDIES_LINE
WIRING, LABOUR, FACTORY_ACCEPTANCE = N.WIRING, N.LABOUR, N.FACTORY_ACCEPTANCE
"""Short names, from N, of the nodes of the core several readings name."""


def rewritten(roots: Iterable[Task], change: Callable[[Task], Task]) -> tuple[Task, ...]:
    """Return the description with each task changed, its subordinates first."""

    def walk(each: Task) -> Task:
        return change(replace(each, children=tuple(walk(child) for child in each.children)))

    return tuple(walk(root) for root in roots)
