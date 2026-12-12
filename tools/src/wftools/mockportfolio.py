# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Generate the portfolio of the volumes the fake back serves (EP-02/L2, US-0240/L3).

The three hundred projects of §4.6.2 that ``getPortfolioProjects`` lists, the witness project
and the offer of the other examples first, and the views summed from the same rows — value,
performance, structure of the costs, risks —, so that the list and the views tell the same
story. ``wftools.mockdata`` writes them in ``fixtures/api/volume/``. Nothing here reads the clock
or draws at random: every value drawn comes from the seed and from what it describes.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import cache
from typing import Any, cast

from wftools import mockcore, mockhistory, mocktext, mocktoday
from wftools.mockids import PROJECTS, RISKS, identifier, universe
from wftools.mockindicators import missing_rates, not_computable
from wftools.mockstructure import (
    CENT,
    LABOR,
    NON_LABOR,
    PROVISION,
    JsonObject,
    JsonValue,
    computable,
    decimal,
    draw,
    money,
    part_share,
    partition,
    share,
)
from wftools.mocktext import PAGE
from wftools.mockwitness import (
    AMENDMENT_MERGED,
    CABLE_FITTER,
    ELECTRICAL_ENGINEERING,
    TODAY,
    by_identifier,
    fixture,
)

AS_OF = TODAY.date()
"""The day of every view of the portfolio: today, the instant of every first example (C4)."""

PROJECT_COUNT = 300

WATCH_THRESHOLD = Decimal("0.9")
ALERT_THRESHOLD = Decimal("0.8")
"""The thresholds of the zones of an index, those of the Vérif of WF-REF-0170-A."""


# --- The portfolio of three hundred projects -------------------------------------------

_SUBJECTS = (
    "Modernisation",
    "Extension",
    "Rénovation",
    "Automatisation",
    "Mise en conformité",
    "Remplacement",
    "Construction",
)
_OBJECTS = (
    "du poste de commande",
    "de la ligne d'essais",
    "de la station de pompage",
    "du banc de mesure",
    "de l'atelier de montage",
    "du réseau de distribution",
    "de la sous-station",
    "du système de supervision",
    "de l'unité de traitement",
    "du magasin automatisé",
    "de la chaufferie",
)
_WIN_PROBABILITIES = ("0.2", "0.3", "0.4", "0.6", "0.8")


def zone(index: Decimal) -> str:
    """Return the zone of an index, as the server classes it by the thresholds (WF-REF-0170)."""
    if index >= WATCH_THRESHOLD:
        return "nominal"
    if index >= ALERT_THRESHOLD:
        return "watch"
    return "alert"


_SITES = ("Lyon", "Grenoble", "Dunkerque", "Toulouse")

UNOPENABLE_EVERY = 7
"""Which generated projects the reader cannot open (WF-PTF-0030): every seventh, by its number.

The list is read by a user without « consulter tous les projets », contributor of the witness,
of the offer and of every other project but these: they count in the totals and show their
label and code, without a link (WF-ADM-0110).
"""


def generated_label(subject: str, thing: str, site: str) -> str:
    """Return a label the witness generates: a subject, an object and a site (WF-QUA-0040).

    The subject and the object are of the vocabulary of the generator, never a real project's.
    """
    if subject not in _SUBJECTS or thing not in _OBJECTS:
        message = f"{subject} {thing} is not of the vocabulary of the generated labels"
        raise ValueError(message)
    return f"{subject} {thing} — {site}"


def generated_labels() -> set[str]:
    """Return the labels the generator gives the projects of the portfolio of §4.6.2."""
    return {str(row["label"]) for row in cast("list[JsonObject]", portfolio()["items"])}


def can_open(n: int) -> bool:
    """Return whether the reader can open the n-th generated project of the portfolio."""
    return n % UNOPENABLE_EVERY != 0


def portfolio() -> JsonObject:
    """Return the answer of getPortfolioProjects: the witness and the offer, then the others."""
    universe = universe_rows()
    taken = {str(row["label"]) for row in universe}
    rows: list[JsonValue] = [*universe]
    # Each generated label is a subject, an object and a site; the witness project and the
    # offer keep theirs, and no other project takes their subject and object.
    names = [
        (subject, thing)
        for thing in _OBJECTS
        for subject in _SUBJECTS
        if f"{subject} {thing}" not in taken
    ]
    for n in range(len(universe) + 1, PROJECT_COUNT + 1):
        rank = n - len(universe) - 1
        label = generated_label(*names[rank % len(names)], _SITES[rank // len(names)])
        rows.append(_portfolio_row(n, label))
    return {
        "scope": {
            "states": ["in_progress", "pricing"],
            "as_of": AS_OF.isoformat(),
            "from": None,
            "to": None,
            "org_node_id": None,
            "org_node_label": None,
            "project_count": PROJECT_COUNT,
        },
        "items": rows,
        # The whole portfolio in one page: the largest page the contract allows.
        "meta": {"limit": 500, "offset": 0, "total": PROJECT_COUNT},
    }


def portfolio_page(answer: JsonObject) -> JsonObject:
    """Return the second page of fifty projects of the list, as the server pages it."""
    items = cast("list[JsonValue]", answer["items"])
    page: JsonObject = dict(answer)
    page["items"] = items[PAGE : 2 * PAGE]
    page["meta"] = {"limit": PAGE, "offset": PAGE, "total": len(items)}
    return page


FILTERED_COST_INDEX_MAX = Decimal("0.9")
FILTERED_DELTA_MIN = Decimal(0)
FILTERED_MARKED_BEFORE = datetime(2026, 4, 1, tzinfo=UTC)
"""The column filters of `portfolio_projects_filtered` (US-2690): the projects whose cost index
is at most the watch threshold, whose projection reaches their budget, and whose last revision
was marked before April — the drifting projects not reviewed since."""


def instant(text: str) -> datetime:
    """Read an instant of the contract, ``2026-03-01T17:00:00Z``, as a moment of time."""
    return datetime.fromisoformat(text)


def _index_number(row: JsonObject, name: str) -> Decimal | None:
    index = row[name]
    if index is None:
        return None
    value = cast("JsonObject", cast("JsonObject", index)["value"])["value"]
    return None if value is None else Decimal(cast("str", value))


def filtered_rows(rows: list[JsonObject]) -> list[JsonObject]:
    """Return the rows the three column filters retain, sorted by the cost index ascending.

    A null column, or an index not computed, is retained by no bound (US-2690). A tie is broken
    by the order of the unsorted list, the label compared by its code points, then by the
    identifier (README of the contract, "A tie in a sort…").
    """
    kept: list[tuple[Decimal, JsonObject]] = []
    for row in rows:
        cost = _index_number(row, "cost_index")
        delta = row["delta_to_reference"]
        marked = row["last_marked_at"]
        if cost is None or delta is None or marked is None:
            continue
        if (
            cost <= FILTERED_COST_INDEX_MAX
            and Decimal(cast("str", delta)) >= FILTERED_DELTA_MIN
            and instant(cast("str", marked)) < FILTERED_MARKED_BEFORE
        ):
            kept.append((cost, row))
    kept.sort(key=lambda pair: (pair[0], str(pair[1]["label"]), str(pair[1]["project_id"])))
    return [row for _, row in kept]


def portfolio_filtered(answer: JsonObject) -> JsonObject:
    """Return the example of the list read with column filters, from the whole list (US-2690)."""
    kept = filtered_rows(cast("list[JsonObject]", answer["items"]))
    value: JsonObject = dict(answer)
    value["items"] = cast("list[JsonValue]", kept)
    value["meta"] = {"limit": PAGE, "offset": 0, "total": len(kept)}
    return mocktext.example(
        f"La liste du portefeuille du §4.6.2 lue avec cost_index_max={FILTERED_COST_INDEX_MAX}, "
        f"delta_to_reference_min={FILTERED_DELTA_MIN}, "
        f"last_marked_at_to={FILTERED_MARKED_BEFORE:%Y-%m-%dT%H:%M:%SZ} "
        f"et sort_by=cost_index : les {mocktext.count(len(kept))} projets en cours dont l'indice "
        f"de coût ne dépasse pas {mocktext.amount(FILTERED_COST_INDEX_MAX, 1)}, dont la "
        f"projection atteint ou dépasse le budget de référence et dont la dernière révision a "
        f"été marquée avant le {mocktext.day(date(2026, 4, 1))}, le plus bas indice en tête. "
        f"Les offres, sans indice ni écart, ne sont retenues par aucune borne de ces colonnes, "
        f"et meta.total compte les seuls projets retenus (WF-IHM-0130, WF-PTF-0040).",
        value,
    )


REFUSED_BOUNDS = (Decimal(1000), Decimal(10_000))
"""The bounds of the reference budget asked inverted: the upper one first, the lower one after."""
REFUSED_MARKING = (datetime(2026, 4, 1, tzinfo=UTC), datetime(2026, 3, 1, tzinfo=UTC))
"""The period of the last marked revision asked inverted: its end before its start."""


def _refusal(pointer: str, minimum: str, correlation: int) -> JsonObject:
    """Return the 422 of a column filter refused, the bound named, the lower one given."""
    return {
        "code": "VALIDATION_FAILED",
        "status": 422,
        "fields": [
            {"pointer": pointer, "code": "VALUE_OUT_OF_RANGE", "params": {"minimum": minimum}}
        ],
        "correlation_id": universe(correlation),
    }


def refusals() -> dict[str, JsonObject]:
    """Return the refusals of the column filters of the list, by file name (US-2690).

    The rule of every column of numbers and of every period of the contract (README): 422, the
    upper bound or the end named by VALUE_OUT_OF_RANGE, ``params.minimum`` the lower bound or the
    start given, in the type of the column.
    """
    low, high = REFUSED_BOUNDS
    start, end = REFUSED_MARKING
    return {
        "portfolio_projects_bounds_inverted.json": mocktext.example(
            f"La liste du portefeuille du §4.6.2 lue entre {mocktext.amount(high)} et "
            f"{mocktext.amount(low)} de budget de référence (reference_budget_min, "
            f"reference_budget_max) : la borne supérieure précède la borne inférieure, et "
            f"reference_budget_max est refusée, désignée par /query/reference_budget_max, la "
            f"borne inférieure nommée, un décimal en chaîne comme la colonne (README du contrat, "
            f"WF-IHM-0130).",
            _refusal("/query/reference_budget_max", f"{high:.2f}", 1196),
        ),
        "portfolio_projects_marking_period_inverted.json": mocktext.example(
            f"La liste du portefeuille du §4.6.2 lue pour les projets dont la dernière révision a "
            f"été marquée du {mocktext.day(start.date())} au {mocktext.day(end.date())} "
            f"(last_marked_at_from, last_marked_at_to) : la fin de la période précède son "
            f"début, et last_marked_at_to est refusé, désigné par /query/last_marked_at_to, le "
            f"début nommé (README du contrat, WF-IHM-0130).",
            _refusal("/query/last_marked_at_to", f"{start:%Y-%m-%dT%H:%M:%SZ}", 1197),
        ),
    }


def universe_rows() -> list[JsonObject]:
    """Return the rows of the witness project and of the offer, from their fixtures.

    The witness project shows its indicators today, read in memory (``mocktoday``), never from
    the file the same command writes, and the instant its last revision was marked, the
    reference, in the chronology of the witness; the offer, without revision, has neither budget
    nor index.
    """
    project = fixture("project")
    indicators = cast("dict[str, Any]", mocktoday.project_today())
    offer = fixture("project_pricing")
    marked = mockhistory.stamp(AMENDMENT_MERGED.instant)
    witness: JsonObject = {
        "project_id": project["project_id"],
        "label": project["label"],
        "code": project["code"],
        "state": project["state"],
        "can_open": True,
        "reference_budget": indicators["reference_budget"],
        "current_estimate": None,
        "win_probability": None,
        "project_manager_projection": indicators["projections"]["project_manager"],
        "delta_to_reference": indicators["projections"]["variance_project_manager"],
        "cost_index": indicators["cost_index"],
        "schedule_index": indicators["schedule_index"],
        "last_marked_at": marked,
    }
    pricing: JsonObject = {
        "project_id": offer["project_id"],
        "label": offer["label"],
        "code": offer["code"],
        "state": offer["state"],
        "can_open": True,
        "reference_budget": None,
        "current_estimate": None,
        "win_probability": offer["win_probability"],
        "project_manager_projection": None,
        "delta_to_reference": None,
        "cost_index": None,
        "schedule_index": None,
        "last_marked_at": None,
    }
    return [witness, pricing]


def _portfolio_row(n: int, label: str) -> JsonObject:
    amount = Decimal(draw(f"amount/{n}", 2_000, 200_000)) * 100
    row: JsonObject = {
        "project_id": identifier(PROJECTS, n),
        "label": label,
        "code": f"PRJ-{n:03d}",
        "can_open": can_open(n),
    }
    if n % 10 == 0:
        pricing: JsonObject = {
            "state": "pricing",
            "reference_budget": None,
            "current_estimate": money(amount),
            "win_probability": _WIN_PROBABILITIES[draw(f"win/{n}", 0, len(_WIN_PROBABILITIES) - 1)],
            "project_manager_projection": None,
            "delta_to_reference": None,
            "cost_index": None,
            "schedule_index": None,
            "last_marked_at": None,
        }
        return row | pricing
    projection = amount * draw(f"projection/{n}", 95, 115) / 100
    marked = MARKED_FROM + timedelta(days=draw(f"marked/{n}", 0, (AS_OF - MARKED_FROM).days - 5))
    progressing: JsonObject = {
        "state": "in_progress",
        "reference_budget": money(amount),
        "current_estimate": None,
        "win_probability": None,
        "project_manager_projection": money(projection),
        "delta_to_reference": money(projection - amount),
        "cost_index": _index(Decimal(draw(f"cost/{n}", 70, 120)) / 100),
        "schedule_index": _index(Decimal(draw(f"schedule/{n}", 70, 120)) / 100),
        "last_marked_at": f"{marked.isoformat()}T17:00:00Z",
    }
    return row | progressing


MARKED_FROM = date(2026, 2, 2)
"""The first day a generated project in progress may have marked its last revision: each has
marked one since, up to five days before today, so that some are overdue (WF-PTF-0110)."""


def _index(value: Decimal) -> JsonObject:
    return {
        "value": {"is_computable": True, "value": decimal(value), "reason": None},
        "zone": zone(value),
    }


# --- The views of the portfolio, summed from its projects ----------------------------------


def period_from(as_of: date) -> date:
    """Return the start of the default period of a day of calculation (``PortfolioFrom``).

    The day twelve months before — the 28th of February for a 29th —, then the day after: the
    twelve months that end on the day of calculation.
    """
    try:
        before = as_of.replace(year=as_of.year - 1)
    except ValueError:
        before = as_of.replace(year=as_of.year - 1, day=28)
    return before + timedelta(days=1)


PERIOD_FROM = period_from(AS_OF)
"""The start of the period of the views that read one: the year up to the day of the examples."""

_RISK_SUBJECTS = (
    "Retard d'approvisionnement",
    "Reprise des fondations",
    "Défaillance d'un sous-traitant",
    "Dérive du coût de l'acier",
    "Indisponibilité d'un poste d'essais",
    "Non-conformité à la réception",
)

_CONVERSION_RATE = "0.4"
"""Ten offers out of pricing over the period, four of them won: the Vérif of WF-PTF-0050-A."""


@dataclass(frozen=True)
class Earned:
    """What a project in progress contributes to the sums of the portfolio (WF-PTF-0020)."""

    budget: Decimal
    planned: Decimal
    earned: Decimal
    actual: Decimal
    projection: Decimal

    @property
    def remaining(self) -> Decimal:
        """The remaining to commit: the projection of the project manager, less the actual cost."""
        return self.projection - self.actual


@cache
def _witness() -> tuple[str, Earned]:
    """Return the witness project, and the values of earned value of its indicators."""
    indicators = cast("dict[str, Any]", mocktoday.project_today())
    return fixture("project")["project_id"], Earned(
        budget=Decimal(indicators["reference_budget"]),
        planned=Decimal(indicators["planned_value"]),
        earned=Decimal(indicators["earned_value"]),
        actual=Decimal(indicators["actual_cost"]),
        projection=Decimal(indicators["projections"]["project_manager"]),
    )


def forget_witness() -> None:
    """Forget the witness computed, so that the next reading computes it from what it reads then."""
    _witness.cache_clear()


def earned(row: JsonObject) -> Earned:
    """Return the values of earned value of a project in progress of the portfolio.

    The witness project's are those of its indicators; another's are drawn so that the indices
    of its row are theirs: an actual cost drawn from its budget, the earned value at its cost
    index, the planned value at its schedule index. The planned value never passes the budget:
    where it would, the three are scaled down together, the indices kept (WF-IND-0020).
    """
    witness, values = _witness()
    if row["project_id"] == witness:
        return values
    budget = Decimal(cast("str", row["reference_budget"]))
    actual = budget * draw(f"spent/{row['project_id']}", 20, 80) / 100
    value = actual * _index_of(row, "cost_index")
    planned = value / _index_of(row, "schedule_index")
    if planned > budget:
        actual, value, planned = (each * budget / planned for each in (actual, value, planned))
    return Earned(
        budget=budget,
        planned=planned.quantize(CENT),
        earned=value.quantize(CENT),
        actual=actual.quantize(CENT),
        projection=Decimal(cast("str", row["project_manager_projection"])),
    )


def _index_of(row: JsonObject, name: str) -> Decimal:
    index = cast("JsonObject", row[name])
    return Decimal(cast("str", cast("JsonObject", index["value"])["value"]))


def _scope(rows: list[JsonObject], states: list[JsonValue], *, period: bool) -> JsonObject:
    return {
        "states": states,
        "as_of": AS_OF.isoformat(),
        "from": PERIOD_FROM.isoformat() if period else None,
        "to": AS_OF.isoformat() if period else None,
        "org_node_id": None,
        "org_node_label": None,
        "project_count": sum(1 for row in rows if row["state"] in states),
    }


def portfolio_value(rows: list[JsonObject]) -> JsonObject:
    """Return the answer of getPortfolioValue over the rows of the portfolio (WF-PTF-0050).

    The order book sums the budgets of the projects in progress, the pipeline the estimates of
    the offers that have one, raw and weighted by their probability of winning; no project of the
    scope is completed, and nothing is delivered.
    """
    offers = [row for row in rows if row["state"] == "pricing" and row["current_estimate"]]
    weighted = sum(
        (
            Decimal(cast("str", row["current_estimate"]))
            * Decimal(cast("str", row["win_probability"]))
            for row in offers
        ),
        Decimal(0),
    )
    return {
        "scope": _scope(rows, ["in_progress", "pricing"], period=True),
        "order_book": money(sum((each.budget for each in _progressing(rows)), Decimal(0))),
        "pipeline_gross": money(
            sum((Decimal(cast("str", row["current_estimate"])) for row in offers), Decimal(0))
        ),
        "pipeline_weighted": money(weighted),
        "delivered": money(Decimal(0)),
        "conversion_rate": {"is_computable": True, "value": _CONVERSION_RATE, "reason": None},
    }


def _progressing(rows: list[JsonObject]) -> list[Earned]:
    return [earned(row) for row in rows if row["state"] == "in_progress"]


def quarters(start: date, end: date) -> tuple[str, ...]:
    """Return the calendar quarters a period touches, the oldest first (G-03, WF-PTF-0070)."""
    first, last = start.year * 4 + (start.month - 1) // 3, end.year * 4 + (end.month - 1) // 3
    return tuple(f"{rank // 4}-Q{rank % 4 + 1}" for rank in range(first, last + 1))


QUARTERS = quarters(PERIOD_FROM, AS_OF)
"""The quarters of the evolution, those the default period touches: from 2025-Q2, whose last
month the period begins in, before any cost was spent, to 2026-Q2, the day's."""


def portfolio_performance(rows: list[JsonObject], quarterly: list[JsonValue]) -> JsonObject:
    """Return the answer of getPortfolioPerformance over the projects in progress (WF-PTF-0070).

    Each index is the ratio of the sums (WF-PTF-0020); the distribution counts each project
    once in the zone of each of its indices, none when its index has no zone; the evolution runs
    over the ``QUARTERS`` of the default period, which the scope gives, as the courses of the
    projects give it (``quarterly``, computed by ``mockportfoliotime.quarterly`` from the same
    projects over time). A project in pricing or completed would count for nothing here.
    """
    sums = _progressing(rows)
    budget = sum((each.budget for each in sums), Decimal(0))
    planned = sum((each.planned for each in sums), Decimal(0))
    value = sum((each.earned for each in sums), Decimal(0))
    actual = sum((each.actual for each in sums), Decimal(0))
    projection = sum((each.projection for each in sums), Decimal(0))
    at_budget = actual + budget - value
    at_rate, at_rate_total = at_observed_rate(budget, actual, value)
    return {
        "scope": _scope(rows, ["in_progress"], period=True),
        "reference_budget": money(budget),
        "cost_index": _ratio_index(value, actual, "no_actual_cost"),
        "schedule_index": _ratio_index(value, planned, "no_planned_value"),
        "cost_variance": money(value - actual),
        "schedule_variance": money(value - planned),
        "projections": {
            "at_budget": money(at_budget),
            "project_manager": money(projection),
            "at_observed_rate": at_rate,
            "variance_at_budget": money(at_budget - budget),
            "variance_project_manager": money(projection - budget),
            "variance_at_observed_rate": None
            if at_rate_total is None
            else money(at_rate_total - budget),
        },
        "zone_distribution": [
            {"index": index, "zone": name, "project_count": count}
            for index in ("cost", "schedule")
            for name, count in _zones(rows, f"{index}_index").items()
        ],
        "quarterly": quarterly,
    }


def _ratio_index(numerator: Decimal, denominator: Decimal, reason: str) -> JsonObject:
    """Return an index of the portfolio: not computable, without a zone, on a null denominator.

    « Présenté comme non calculable, jamais comme zéro ni comme infini » (WF-IND-0010): a
    portfolio with no project in progress, or none that spent, planned or earned anything. To
    four places, as every ratio (README, « Une part… », G-08).
    """
    if denominator == 0:
        return {"value": {"is_computable": False, "value": None, "reason": reason}, "zone": None}
    return _index(share(numerator / denominator))


def at_observed_rate(
    budget: Decimal, actual: Decimal, value: Decimal
) -> tuple[JsonObject, Decimal | None]:
    """Return the projection at the observed rate, and its amount: none when not computable.

    Not computable without cost, or without value.

    The reason is the first grandeur null (WF-IND-0050): the actual cost, which makes the cost
    index not computable, else the earned value, which makes it null.
    """
    if actual == 0:
        reason = "no_actual_cost"
    elif value == 0:
        reason = "no_earned_value"
    else:
        at_rate = (actual + (budget - value) * actual / value).quantize(CENT)
        return {"is_computable": True, "value": money(at_rate), "reason": None}, at_rate
    return {"is_computable": False, "value": None, "reason": reason}, None


def _zones(rows: list[JsonObject], name: str) -> dict[str, int]:
    counted = Counter(
        cast("JsonObject", row[name])["zone"]
        for row in rows
        if row["state"] == "in_progress" and row[name] is not None
    )
    return {zone: counted[zone] for zone in ("nominal", "watch", "alert")}


_LABOR_SHARE = Decimal("0.55")
_REMAINING_LABOR_SHARE, _REMAINING_NON_LABOR_SHARE = Decimal("0.5"), Decimal("0.4")
"""How the budgets and the remaining to commit of the portfolio part by nature: the budget the
labour its share and the non-labour the rest, the reference budget being without the provision
lines (WF-IND-0020, G-15); the remaining to commit the provision too, the rest of its parts."""

ENGINEER, TECHNICIAN = universe(451), universe(452)
"""The roles of the universe the labour of the generated projects parts between: the electrical
engineer and the commissioning technician. The cable fitter, active, works on the witness alone,
which gives him the wiring since EP-02/L27, from September 2027: the aggregated workload shows him
without load on its horizon, at his capacity, and the cost structure counts his labour in his own
node of organisation (G-10)."""


def cable_fitter_labour() -> Decimal:
    """Return the budgeted labour of the cable fitter: that of the lines of the witness he bears."""
    lines = (row.node.get("estimate_line") for row in mockcore.current())
    return sum(
        (
            Decimal(cast("str", line["budgeted_amount"]))
            for line in lines
            if isinstance(line, dict) and line["resource_role_id"] == CABLE_FITTER
        ),
        Decimal(0),
    )


def role_shares(project_id: JsonValue) -> dict[str, Decimal]:
    """Part the labour of a generated project between the roles, by a share drawn for it.

    The electrical engineer from 55 to 80 %, the commissioning technician the rest.
    """
    engineer = Decimal(draw(f"roles/{project_id}/engineer", 55, 80)) / 100
    return {ENGINEER: engineer, TECHNICIAN: 1 - engineer}


def portfolio_cost_structure(rows: list[JsonObject]) -> JsonObject:
    """Return the answer of getPortfolioCostStructure over the projects in progress (WF-PTF-0080).

    The budget parts between the labour and the non-labour, without the provision lines as the
    reference budget (WF-IND-0020); the remaining to commit between the three natures of the
    universe, the provisions taking what is left; the parts sum to their totals. The labour parts
    between the nodes of organisation of the roles that bear it: the cable fitter's, that of the
    witness, in the cabling workshop, the rest in the node of the two roles of the generated
    projects. No project of the list is completed, and the request adds no offer: the period is
    the default.
    """
    sums = _progressing(rows)
    budget = sum((each.budget for each in sums), Decimal(0))
    remaining = sum((each.remaining for each in sums), Decimal(0))
    natures = [
        (nature["cost_type_id"], nature["label"])
        for nature in by_identifier("cost_types", "cost_type_id")
    ]
    labour = (budget * _LABOR_SHARE).quantize(CENT)
    budgets = {LABOR: labour, NON_LABOR: budget - labour}
    of_role = {
        role["resource_role_id"]: role["org_node_id"] for role in fixture("resource_roles")["items"]
    }
    named = {node["org_node_id"]: node["label"] for node in fixture("org_nodes")}
    witness = fixture("project")["project_id"]
    counted = any(r["project_id"] == witness and r["state"] == "in_progress" for r in rows)
    cabling = cable_fitter_labour() if counted else Decimal(0)
    by_node = {of_role[ENGINEER]: budgets[LABOR] - cabling, of_role[CABLE_FITTER]: cabling}
    return {
        "scope": _scope(rows, ["in_progress"], period=True),
        "budget_by_cost_type": _by_key(
            [(key, label) for key, label in natures if key in budgets], budgets, budget
        ),
        "remaining_by_cost_type": _by_key(
            natures,
            _parts(remaining, (_REMAINING_LABOR_SHARE, _REMAINING_NON_LABOR_SHARE)),
            remaining,
        ),
        "labor_by_org_node": _by_key(
            [(node, named[node]) for node in by_node], by_node, budgets[LABOR]
        ),
    }


def portfolio_cost_structure_missing_rate(rows: list[JsonObject]) -> JsonObject:
    """Return the same answer if the witness lacked the hourly rate of its labour (#4283, #4349).

    The labour of the witness, that of the cable fitter, is not computed: it enters no amount, and
    the nature and the node it falls under are not computed — their ``share`` not computable,
    reason ``hourly_rate_missing``, ``params.missing_rates`` naming the category and the year,
    their ``amount`` the sum of what the other projects compute. Every other share of the same
    breakdown, whose total is not computed, is not computable either, without ``params``
    (``getPortfolioCostStructure``, WF-DEV-0010).
    """
    witness = fixture("project")["project_id"]
    if not any(r["project_id"] == witness and r["state"] == "in_progress" for r in rows):
        message = "the witness is not in progress in the rows: it has no labour to leave out"
        raise ValueError(message)
    answer = portfolio_cost_structure(rows)
    found = mocktoday.witness().today
    absent = missing_rates(found, found.lines, frozenset({ELECTRICAL_ENGINEERING}))
    cabling = cable_fitter_labour()
    node = next(
        role["org_node_id"]
        for role in fixture("resource_roles")["items"]
        if role["resource_role_id"] == CABLE_FITTER
    )
    budgeted = next(
        Decimal(cast("str", part["amount"]))
        for part in cast("list[JsonObject]", answer["budget_by_cost_type"])
        if part["key"] == LABOR
    )
    # The witness bears the same share of the labour of the remaining as of that of the budget.
    borne = cabling / budgeted
    for name, concerned, ratio in (
        ("budget_by_cost_type", LABOR, borne),
        ("remaining_by_cost_type", LABOR, borne),
        ("labor_by_org_node", node, Decimal(1)),
    ):
        for part in cast("list[JsonObject]", answer[name]):
            if part["key"] == concerned:
                amount = Decimal(cast("str", part["amount"]))
                part["amount"] = money(amount - (amount * ratio).quantize(CENT))
                part["share"] = not_computable("hourly_rate_missing", {"missing_rates": absent})
            else:
                part["share"] = not_computable("hourly_rate_missing")
    return answer


def _parts(total: Decimal, shares: tuple[Decimal, Decimal]) -> dict[str, Decimal]:
    """Part a remaining to commit by nature: labour and non-labour their shares, provision the rest.

    Each part is named by its nature, never by its place among the natures of the universe.
    """
    labour, non_labour = ((total * part).quantize(CENT) for part in shares)
    return {LABOR: labour, NON_LABOR: non_labour, PROVISION: total - labour - non_labour}


def _by_key(
    keys: list[tuple[str, str]], amounts: dict[str, Decimal], total: Decimal
) -> list[JsonValue]:
    found = partition([amounts[key] for key, _ in keys], total)
    return [
        {
            "key": key,
            "label": label,
            "amount": money(amounts[key]),
            "share": part_share(part),
        }
        for (key, label), part in zip(keys, found, strict=True)
    ]


@dataclass(frozen=True)
class Risk:
    """An identified risk of a project in progress of the portfolio, in its cell of the matrix."""

    row: JsonObject
    risk_id: str
    label: str
    probability: Decimal
    severity: Decimal
    severity_ratio: Decimal
    provision: Decimal
    cell: tuple[int, int]


_MOST_LIKELY, _HEAVIEST = Decimal("0.9"), Decimal("0.2")
"""The upper bounds drawn in the last level of each axis of the matrix, which has none."""


def _bounds(level: JsonObject, last: Decimal) -> tuple[Decimal, Decimal]:
    upper = level["upper"]
    lower = Decimal(cast("str", level["lower"]))
    return lower, last if upper is None else Decimal(cast("str", upper))


def _within(key: str, level: JsonObject, last: Decimal) -> Decimal:
    """Draw a ratio within the bounds of a level of the matrix, by thousandths, bounds excluded."""
    lower, upper = _bounds(level, last)
    return Decimal(draw(key, int(lower * 1000) + 1, int(upper * 1000) - 1)) / 1000


def identified_risks(rows: list[JsonObject]) -> list[Risk]:
    """Return the identified risks of the projects in progress of the portfolio.

    The witness project brings those of its register. Every other project in progress has up to
    three: each drawn in a cell of the matrix first, then its probability and its severity — a
    part of the budget of its project — within the bounds of the levels of that cell
    (`risk_matrix`), and its provision the severity weighted by the probability (WF-RIS-0010).
    The register and the matrix are read in memory (``mockhistory``), never from the files the
    same command writes.
    """
    witness = fixture("project")["project_id"]
    read = mockhistory.readings()
    register = cast("list[dict[str, Any]]", cast("dict[str, Any]", read["risks"])["items"])
    matrix = cast("dict[str, Any]", read["risk_matrix"])
    levels = {"probability": matrix["probability_levels"], "severity": matrix["severity_levels"]}
    ratios = {
        point["risk_id"]: Decimal(point["severity_ratio"]["value"]) for point in matrix["points"]
    }
    risks: list[Risk] = []
    for row in rows:
        if row["state"] != "in_progress":
            continue
        if row["project_id"] == witness:
            risks.extend(
                Risk(
                    row=row,
                    risk_id=risk["risk_id"],
                    label=risk["label"],
                    probability=Decimal(risk["probability"]),
                    severity=Decimal(risk["severity"]),
                    severity_ratio=ratios[risk["risk_id"]],
                    provision=Decimal(risk["provision_amount"]),
                    cell=(
                        risk["matrix_cell"]["probability_level"],
                        risk["matrix_cell"]["severity_level"],
                    ),
                )
                for risk in register
                if risk["state"] == "identified"
            )
            continue
        budget = Decimal(cast("str", row["reference_budget"]))
        for rank in range(draw(f"risks/{row['project_id']}", 0, 3)):
            key = f"risk/{row['project_id']}/{rank}"
            cell = (draw(f"{key}/probability", 1, 4), draw(f"{key}/severity", 1, 4))
            probability = _within(f"{key}/chance", levels["probability"][cell[0] - 1], _MOST_LIKELY)
            severity = (
                budget * _within(f"{key}/weight", levels["severity"][cell[1] - 1], _HEAVIEST)
            ).quantize(CENT)
            risks.append(
                Risk(
                    row=row,
                    risk_id=identifier(RISKS, len(risks) + 1),
                    label=_RISK_SUBJECTS[draw(f"{key}/subject", 0, len(_RISK_SUBJECTS) - 1)],
                    probability=probability,
                    severity=severity,
                    severity_ratio=share(severity / budget),
                    provision=(severity * probability).quantize(CENT),
                    cell=cell,
                )
            )
    return risks


def risky_projects(rows: list[JsonObject]) -> set[str]:
    """Return the identifiers of the projects in progress that have identified risks."""
    return {cast("str", risk.row["project_id"]) for risk in identified_risks(rows)}


def project_coverage(row: JsonObject) -> tuple[Decimal, Decimal]:
    """Return the reserve of reference of a project in progress or completed, and its occurred cost.

    Its reserve from 2.5 to 5.5 % of its reference budget; one project in four has had risks
    occur, whose cost at occurrence is from 0.1 to 1.5 % of its budget (WF-RIS-0050).
    """
    key = f"coverage/{row['project_id']}"
    budget = Decimal(cast("str", row["reference_budget"]))
    reserve = (budget * draw(f"{key}/reserve", 25, 55) / 1000).quantize(CENT)
    if draw(f"{key}/occurred", 0, 3) != 0:
        return reserve, Decimal("0.00")
    return reserve, (budget * draw(f"{key}/cost", 1, 15) / 1000).quantize(CENT)


def by_label(entry: JsonObject) -> tuple[str, str]:
    """Rank a project or a role by its label in code points, then its identifier (#4507)."""
    return cast("str", entry["label"]), str(entry.get("project_id", entry.get("resource_role_id")))


def portfolio_risks(rows: list[JsonObject]) -> JsonObject:
    """Return the answer of getPortfolioRisks over the projects in progress (WF-PTF-0090).

    The total, the heaviest and the matrix are those of the identified risks
    (`identified_risks`), each a point of the matrix with its project (#1053), ranked by the label
    of its project in code points, then by its identifier, the risks of a project in the order of
    their declaration (#4507); the risks that
    occurred or were dismissed over the period are the witness project's and a drawn sum. The
    reserve and the coverage are summed over the projects in progress and completed (G-06): none
    of the list is completed, but one given counts in them.
    """
    read = mockhistory.readings()
    register = cast("list[dict[str, Any]]", cast("dict[str, Any]", read["risks"])["items"])
    risks = identified_risks(rows)
    total = sum((risk.provision for risk in risks), Decimal(0))
    heaviest = sorted(risks, key=lambda risk: -risk.provision)[:10]
    matrix = cast("dict[str, Any]", read["risk_matrix"])
    counted = Counter(risk.cell for risk in risks)
    zones = {
        (cell["probability_level"], cell["severity_level"]): cell["zone"]
        for cell in matrix["cells"]
    }
    occurred = sum(
        (Decimal(risk["provision_amount"]) for risk in register if risk["state"] == "occurred"),
        Decimal(draw("risks/occurred", 2_000, 9_000) * 1_000),
    )
    dismissed = sum(
        (Decimal(risk["provision_amount"]) for risk in register if risk["state"] == "dismissed"),
        Decimal(draw("risks/dismissed", 2_000, 9_000) * 1_000),
    )
    # The coverage of the risks (WF-RIS-0050), summed over the projects in progress and completed
    # (WF-PTF-0090): the witness brings its own, every other project its reserve and the cost of
    # its occurred risks (``coverage``); the provisions remaining are those of the identified risks.
    coverage = cast("dict[str, Any]", read["risk_coverage"])
    reserves = [Decimal(coverage["reserve"])]
    occurred_costs = [Decimal(coverage["occurred_cost"])]
    witness = fixture("project")["project_id"]
    for row in rows:
        if row["state"] in {"in_progress", "completed"} and row["project_id"] != witness:
            reserve_of, occurred_of = project_coverage(row)
            reserves.append(reserve_of)
            occurred_costs.append(occurred_of)
    reserve = sum(reserves, Decimal(0))
    remaining = total
    occurred_cost = sum(occurred_costs, Decimal(0))
    # The lines of the occurred risks of the other projects are re-estimated at their cost at
    # occurrence: only the witness's drift (#1761).
    drifted = occurred_cost - occurred_costs[0] + Decimal(coverage["occurred_reestimated"])
    return {
        "scope": _scope(rows, ["in_progress"], period=True),
        "identified_total": money(total),
        "heaviest": [
            {
                "risk_id": risk.risk_id,
                "label": risk.label,
                "project_id": risk.row["project_id"],
                "project_label": risk.row["label"],
                "can_open": risk.row["can_open"],
                "provision_amount": money(risk.provision),
            }
            for risk in heaviest
        ],
        "matrix": {
            "probability_levels": matrix["probability_levels"],
            "severity_levels": matrix["severity_levels"],
            "cells": [
                cell | {"count": counted[cell["probability_level"], cell["severity_level"]]}
                for cell in matrix["cells"]
            ],
            "points": [
                {
                    "risk_id": risk.risk_id,
                    "label": risk.label,
                    "probability": str(risk.probability),
                    "severity_amount": money(risk.severity),
                    "severity_ratio": computable(str(risk.severity_ratio)),
                    "provision_amount": money(risk.provision),
                    "state": "identified",
                    "zone": zones[risk.cell],
                    "project_id": risk.row["project_id"],
                    "project_label": risk.row["label"],
                    "can_open": risk.row["can_open"],
                }
                for risk in sorted(risks, key=lambda risk: by_label(risk.row))
            ],
            "totals": {
                "identified": money(total),
                "occurred": money(occurred),
                "dismissed": money(dismissed),
                "total": money(total + occurred + dismissed),
                "reserve": money(reserve),
            },
        },
        "coverage": {
            "reserve": money(reserve),
            "remaining_provisions": money(remaining),
            "occurred_cost": money(occurred_cost),
            "occurred_reestimated": money(drifted),
            "coverage_variance": money(reserve - remaining - occurred_cost),
        },
        "period_outcome": {
            "occurred_provisions": money(occurred),
            "dismissed_provisions": money(dismissed),
        },
    }


def risk_volume(rows: list[JsonObject]) -> str:
    """Say which volumes of §4.6.2 the risks of the portfolio hold, and which they do not."""
    risks = identified_risks(rows)
    projects = len({cast("str", risk.row["project_id"]) for risk in risks})
    count = mocktext.count
    return (
        f"{count(len(risks))} risques identifiés sur {count(projects)} projets — le registre du "
        f"témoin et jusqu'à trois par autre projet, une provision sans devis propre, et non les "
        f"trente risques par projet, chacun d'une vingtaine de tâches, que le §4.6.2 suppose"
    )
