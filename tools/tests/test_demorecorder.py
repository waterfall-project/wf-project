# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The flight recorder is built by the rules of the demonstration set, and its loader will take it.

What the loader judges before it writes — the years of the grid of the rates, the events past, the
keys named — is computed here, with what the story promises: the risks covered as the affair
goes, the fire test over when the review says it failed, the two optional tranches in every offer
and left alone since the order.
"""

import json
from datetime import date, timedelta
from functools import cache
from math import ceil
from typing import TYPE_CHECKING, Any

from wftools import demodata, demodrone, demorecorder, demorecorderstory, demoreference
from wftools.demodrone import RATE_YEAR
from wftools.demojson import Writer

if TYPE_CHECKING:
    from collections.abc import Iterable

WRITER = Writer(RATE_YEAR)
OFFERS = (
    demorecorder.first_offer,
    demorecorder.second_offer,
    demorecorder.third_offer,
    demorecorder.fourth_offer,
    demorecorder.fifth_offer,
)
# The anchors the set is loaded at from now on: the month of this writing, and the months after.
ANCHORS = ((2026, 12), (2027, 1), (2027, 2), (2027, 3), (2027, 4), (2027, 5), (2027, 6))
# The working days a date computed here may be off those of the engine.
MARGIN = 3
SATURDAY = 5


@cache
def _document() -> dict[str, Any]:
    return json.loads(demodata.projects()["projects/enregistreur.json"])["value"]


@cache
def _story() -> demorecorderstory.Story:
    return demorecorderstory.story(WRITER)


def _events(kind: str) -> list[dict[str, Any]]:
    return [each for each in _document()["events"] if each["type"] == kind]


def _changed(tasks: dict[str, Any], change: dict[str, Any]) -> None:
    """Apply an operation of an event to the tasks, as the loader does."""
    if change["op"] == "add":
        assert change["task"]["key"] not in tasks
        assert change["task"].get("parent") in (None, *tasks)
        tasks[change["task"]["key"]] = dict(change["task"])
    elif change["op"] == "remove":
        gone = {change["task"]}
        for key, task in tasks.items():
            if task.get("parent") in gone:
                gone.add(key)
        for key in gone:
            del tasks[key]
        for task in tasks.values():
            held = task.get("links", [])
            task["links"] = [each for each in held if each["after"] not in gone]
    elif change["op"] in ("set", "lines"):
        task = tasks[change["task"]]
        task.update({k: v for k, v in change.items() if k not in ("op", "task")})
    else:
        lines = {line["key"] for line in tasks[change["task"]]["lines"]}
        assert change["line"] in lines, change


def _risked(tasks: dict[str, Any], own: dict[str, Any], change: dict[str, Any]) -> None:
    """Apply an operation on a risk: its own estimate joins the tasks when it occurs."""
    if change["op"] == "declare":
        assert change["key"] not in own
        assert change["provision_task"] in tasks
        for task in change["tasks"]:
            assert {link["after"] for link in task["links"]} <= set(tasks), task["key"]
        own[change["key"]] = change["tasks"]
    elif change["op"] == "occur":
        for task in own.pop(change["key"]):
            tasks[task["key"]] = dict(task)
    elif change["state"] == "dismissed":
        del own[change["key"]]
    else:
        assert change["key"] in own


@cache
def _replayed() -> list[dict[str, Any]]:
    """Give the tasks of the recorder as each event of its file leaves them, risks occurred too."""
    tasks: dict[str, Any] = {}
    own: dict[str, Any] = {}
    states: list[dict[str, Any]] = []
    for event in _document()["events"]:
        for change in event.get("changes", ()):
            _changed(tasks, change)
        for change in event.get("risks", ()):
            _risked(tasks, own, change)
        states.append({key: dict(value) for key, value in tasks.items()})
    return states


def _produced(tasks: dict[str, Any], key: str) -> set[str]:
    found = set(tasks[key].get("produces", ()))
    for name, task in tasks.items():
        if task.get("parent") == key:
            found |= _produced(tasks, name)
    return found


def _inputs(tasks: dict[str, Any], key: str) -> set[str]:
    found: set[str] = set()
    current: str | None = key
    while current is not None:
        for link in tasks[current].get("links", ()):
            found |= _produced(tasks, link["after"])
        current = tasks[current].get("parent")
    return found


def _leaves(tasks: dict[str, Any]) -> list[str]:
    parents = {task.get("parent") for task in tasks.values()}
    return [key for key in tasks if key not in parents]


# --- The calendar: the days of the story, for an anchor ------------------------------------------


def _month(anchor: tuple[int, int], months: int) -> tuple[int, int]:
    count = anchor[0] * 12 + anchor[1] - 1 + months
    return count // 12, count % 12 + 1


def _day(anchor: tuple[int, int], when: dict[str, Any]) -> date:
    year, month = _month(anchor, when["month"])
    if when["day"] != "first_monday":
        return date(year, month, when["day"])
    first = date(year, month, 1)
    return first + timedelta(days=(7 - first.weekday()) % 7)


def _start(anchor: tuple[int, int]) -> date:
    """Give the first day worked of the planning."""
    day = _day(anchor, _document()["planning_start"])
    while day.weekday() >= SATURDAY:
        day += timedelta(days=1)
    return day


def _worked(anchor: tuple[int, int], month: int) -> int:
    """Count the days worked from the start of the planning to the review of a month, included."""
    start = _start(anchor)
    review = _day(anchor, {"month": demorecorderstory.ORDER_MONTH + month, "day": "first_monday"})
    days = (start + timedelta(days=each) for each in range((review - start).days + 1))
    return sum(1 for each in days if each.weekday() < SATURDAY)


def _finish(month: int, key: str) -> int:
    """Give the working day a task finishes on, in the plan the review of a month leaves."""
    return _story().plans[month].schedule()[key][1]


def _over_between(key: str, month: int) -> None:
    """Check a task finishes after the review before that of a month, and before that one."""
    for anchor in ANCHORS:
        assert _finish(month - 1, key) > _worked(anchor, month - 1) + MARGIN, (key, anchor)
        assert _finish(month, key) <= _worked(anchor, month) - MARGIN, (key, anchor)


# --- The rules of the set -----------------------------------------------------------------------


def test_the_inputs_of_each_task_are_what_its_predecessors_hand_over() -> None:
    for tasks in _replayed():
        for key, task in tasks.items():
            lines = task.get("lines", ())
            if task.get("milestone") or not any("role" in line for line in lines):
                continue
            described = task["description"]
            assert described.startswith("Périmètre : "), key
            listed = described.split("\nEntrées : ")[1].split("\nSorties : ")[0]
            expected = _inputs(tasks, key)
            assert set(listed.removesuffix(".").split(" ; ")) == (expected or {"contrat"}), key


def test_the_recorder_holds_some_three_hundred_tasks_and_lines_on_the_leaves_alone() -> None:
    for tasks in _replayed():
        leaves = _leaves(tasks)
        assert 250 <= len(leaves) <= 330, len(leaves)
        assert all(not task.get("lines") for key, task in tasks.items() if key not in leaves)
        assert all(len(task.get("lines", ())) <= 3 for task in tasks.values())


def test_a_broken_down_task_holds_three_or_four_subtasks_of_a_week_or_two() -> None:
    tasks = _replayed()[-1]
    children: dict[str | None, list[str]] = {}
    for key, task in tasks.items():
        children.setdefault(task.get("parent"), []).append(key)
    recaps = [
        key
        for key, held in children.items()
        if key is not None
        and all(each.startswith(f"{key}-") for each in held)
        and all(int(tasks[each].get("duration", "99d").removesuffix("d")) <= 10 for each in held)
    ]
    assert len(recaps) >= 15, recaps
    for key in recaps:
        assert len(children[key]) in (3, 4), key


def test_each_order_item_is_borne_by_one_task_and_each_review_bears_its_own() -> None:
    for tasks in _replayed():
        borne = [task["order_item"] for task in tasks.values() if "order_item" in task]
        assert len(borne) == len(set(borne))
    last = _replayed()[-1]
    reviews = {key: last[key]["order_item"] for key in demodrone.MILESTONES_OF_REVIEW}
    assert set(reviews.values()) == {item for item, *_ in demodrone.ORDER_ITEMS}
    # The series hands its order item over at its last delivery; the support has no single task.
    borne = {task["order_item"]: key for key, task in last.items() if "order_item" in task}
    assert borne["liv-eq"] == "liv-flotte"
    assert set(borne) | {"liv-mco"} == {item for item, *_ in demorecorder.ORDER_ITEMS}


def test_each_purchase_is_committed_by_its_order_after_the_confirmed_time() -> None:
    tasks = _replayed()[-1]
    deliveries = {key: task for key, task in tasks.items() if key.startswith("liv-")}
    purchases = {key: task for key, task in deliveries.items() if task.get("lines")}
    assert len(purchases) >= 10
    optional = {f"liv-{key}" for key, *_ in demorecorder.SERIES_PURCHASES} | {"liv-rmco"}
    assert optional < set(purchases)
    for key, task in purchases.items():
        order = key.replace("liv-", "cmd-", 1)
        [link] = task["links"]
        assert link["after"] == order, key
        weeks, odd = divmod(int(link["lag"].removesuffix("d")), 5)
        assert not odd
        assert tasks[order]["milestone"]
        # Nobody has ordered what an optional tranche buys: its supplier announced a time.
        said = tasks[order]["description"]
        if key in optional:
            assert said == f"Délai annoncé par le fournisseur à la consultation : {weeks} semaines."
        else:
            assert "AR reçu le {fin}" in said, key
        assert [line["engaged_by"] for line in task["lines"]] == [order], key


def test_the_subcontract_is_paid_by_its_four_milestones() -> None:
    tasks = _replayed()[-1]
    amounts = [
        int(tasks[f"st-q-{stage}"]["lines"][0]["unit_disbursement"])
        for stage in ("sig", "pdr", "cdr", "rec")
    ]
    assert sum(amounts) == demorecorder.SURVIVAL.amount
    assert [amount * 100 // sum(amounts) for amount in amounts] == [20, 25, 25, 30]


def _priced(tasks: dict[str, Any], keys: Iterable[str]) -> float:
    """Sum what the lines of some tasks estimate, at the rates of the estimate."""
    return sum(
        float(line["hours"]) * WRITER.rate(line["role"])
        if "role" in line
        else float(line["unit_disbursement"]) * float(line["quantity"])
        for key in keys
        for line in tasks[key].get("lines", ())
    )


def _under(tasks: dict[str, Any], top: str) -> set[str]:
    """Name a task and all it holds."""
    found = {top}
    for key, task in tasks.items():
        if task.get("parent") in found:
            found.add(key)
    return found


def _euros(amount: float) -> str:
    return f"{round(amount):,} €".replace(",", " ")


def test_the_support_is_priced_from_its_parameters_a_lump_sum_a_year() -> None:
    year = demorecorder.support()
    assert (round(year.failures, 2), year.repair_hours, year.stock) == (8.96, 45, 3)
    yearly = year.yearly(WRITER.rate("ING-SOUT"), WRITER.rate("TECH-ESSAI"))
    stock = year.stock * demorecorder.SPARE_PRICE
    described = _document()["project"]["description"]
    assert year.figures() in described
    assert f"forfait annuel de {_euros(yearly)} et un stock initial de {_euros(stock)}" in described
    assert year.figures() in _events("offer")[0]["description"]
    for tasks in _replayed():
        assert tasks["opt-mco"]["work_package"] == "lot-opt-mco"
        years = [f"mco-an{number}" for number in range(1, demorecorder.SUPPORT_YEARS + 1)]
        assert _under(tasks, "opt-mco") == {"opt-mco", "cmd-rmco", "liv-rmco", *years}
        after = ["liv-flotte", *years]
        for key, before in zip(years, after, strict=False):
            task = tasks[key]
            assert task["duration"] == "240d"
            assert before in {link["after"] for link in task["links"]}, key
            assert year.figures() in task["description"]
            steering, repair, parts = task["lines"]
            assert (steering["role"], steering["hours"]) == (
                "ING-SOUT",
                str(demorecorder.STEERING_HOURS),
            )
            assert (repair["role"], repair["hours"]) == ("TECH-ESSAI", str(year.repair_hours))
            assert parts["unit_disbursement"] == str(demorecorder.REPAIR_PARTS)
            assert parts["quantity"] == str(round(year.failures))
            # The lump sum of the task is the one the description of the project says.
            assert round(_priced(tasks, [key])) == yearly, key
        [spares] = tasks["liv-rmco"]["lines"]
        assert (spares["unit_disbursement"], spares["quantity"]) == (
            str(demorecorder.SPARE_PRICE),
            str(year.stock),
        )


def test_the_series_is_made_in_lots_with_its_purchases_and_its_labour() -> None:
    lots, size = demorecorder.SERIES_LOTS, demorecorder.LOT_SIZE
    assert lots * size == demorecorder.UNITS == 2 * demorecorder.AIRCRAFT
    bought = [f"liv-{key}" for key, *_ in demorecorder.SERIES_PURCHASES]
    for tasks in _replayed():
        assert tasks["opt-serie"]["work_package"] == "lot-opt-serie"
        held = _under(tasks, "opt-serie")
        for key in bought:
            [line] = tasks[key]["lines"]
            assert key in held
            assert line["quantity"] == str(demorecorder.UNITS), key
            assert [link["after"] for link in tasks[key.replace("liv-", "cmd-")]["links"]] == [
                "prr"
            ]
        for lot in range(1, lots + 1):
            steps = [f"lot{lot}-{suffix}" for suffix in ("mont", "caps", "integ", "rec")]
            assert _under(tasks, f"lot{lot}") == {f"lot{lot}", *steps}
            assert tasks[f"lot{lot}"]["parent"] == "opt-serie"
            assert f"{(lot - 1) * size + 1} à {lot * size}" in tasks[f"lot{lot}"]["label"]
            for key in steps:
                assert all("role" in line for line in tasks[key]["lines"]), key
            # The first lot waits for what the series buys, the next ones for the lot before.
            first = {link["after"] for link in tasks[steps[0]]["links"]}
            assert first == ({"ordo-serie", *bought} if lot == 1 else {f"lot{lot - 1}-integ"})
        assert [link["after"] for link in tasks["liv-mi"]["links"]] == [f"lot{lots // 2}-rec"]
        assert [link["after"] for link in tasks["liv-flotte"]["links"]] == [f"lot{lots}-rec"]
        # A recorder of the series costs less than the spare the support buys.
        assert 0.7 <= _priced(tasks, held) / demorecorder.UNITS / demorecorder.SPARE_PRICE < 1
    described = _document()["project"]["description"]
    assert f"Série : {_euros(_priced(_replayed()[-1], _under(_replayed()[-1], 'opt-serie')))}." in (
        described
    )


def test_the_optional_tranches_are_in_every_offer_and_nobody_has_affirmed_them() -> None:
    described = _document()["project"]["description"]
    assert "non affermies" in described
    assert "chiffrées à part" not in json.dumps(_document(), ensure_ascii=False)
    plan = _story().plans[demorecorderstory.REVIEW_COUNT + 1]
    firm = demorecorder.firm(plan)
    optional = {key for key in plan.items if key not in firm.items}
    assert {"opt-serie", "lot1-mont", "liv-flotte", "opt-mco", "liv-rmco", "mco-an1"} <= optional
    assert {"fai-fab", "fai-ctl", "prr", "recette", "appro", "st"} <= set(firm.items)
    assert all(plan.items[key].package in demorecorder.OPTIONS for key in ("opt-serie", "opt-mco"))
    packages = [each["key"] for each in _document()["work_packages"]]
    assert packages[-2:] == list(demorecorder.OPTIONS)
    # The same in the five offers: the first one adds them, no other event names them since.
    assert optional <= set(_replayed()[0])
    for event in _document()["events"][1:]:
        named = {
            change["task"] if isinstance(change["task"], str) else change["task"]["key"]
            for change in event.get("changes", ())
        }
        assert not named & optional, event["type"]
    # The firm tranche lasts what it lasted: nothing of it waits for an optional task.
    for key in firm.items:
        assert not {name for name, _ in plan.items[key].after} & optional, key
    for offered in OFFERS:
        whole, alone = offered(), demorecorder.firm(offered())
        assert whole.schedule()["recette"] == alone.schedule()["recette"]
        assert demorecorder.quarters(whole) == ceil(
            alone.schedule()["recette"][1] / demorecorder.QUARTER
        )
    # Not affirmed: they start after the last review, so they bear no progress nor actual cost.
    dated = plan.schedule()
    for anchor in ANCHORS:
        today = _worked(anchor, demorecorderstory.REVIEW_COUNT)
        assert all(dated[key][0] > today + MARGIN for key in optional), anchor


def test_five_offers_each_cheaper_than_the_one_before_and_the_last_the_reference() -> None:
    offers = _events("offer")
    assert [each["name"] for each in offers] == [f"Offre v{rank}" for rank in range(1, 6)]
    assert offers[0]["description"].startswith("Première offre")
    assert [each["description"].split(" : ")[0] for each in offers[1:4]] == [
        "Optimisation budgétaire",
        "Optimisation budgétaire",
        "Optimisation de délai",
    ]
    plans = [each() for each in OFFERS]
    budgets = [WRITER.budget(each) for each in plans]
    assert budgets == sorted(budgets, reverse=True)
    assert len(set(budgets)) == len(budgets)
    # The optional tranches weigh the same in each: the firm tranche alone gets cheaper.
    options = [WRITER.budget(each) - WRITER.budget(demorecorder.firm(each)) for each in plans]
    assert len(set(options)) == 1
    assert 0.25 <= options[-1] / budgets[-1] <= 0.35
    ends = [each.schedule()["recette"][1] for each in plans]
    # Four to five years of realization, the fourth offer the one that shortens it.
    assert all(4 * 12 * 21.2 <= end <= 5 * 12 * 21.75 for end in ends), ends
    assert ends[3] < ends[2] == ends[1]
    events = _document()["events"]
    assert events.index(offers[-1]) + 1 == events.index(_events("order")[0])


# --- What the loader judges ---------------------------------------------------------------------


def test_the_events_are_past_and_ordered_and_a_review_falls_each_month_to_the_anchor() -> None:
    document = _document()
    whens = [document["created"], *(each["at"] for each in document["events"])]
    for anchor in ANCHORS:
        instants = [(_day(anchor, each), each["hour"]) for each in whens]
        assert instants == sorted(set(instants))
        assert instants[-1][0] == _day(anchor, {"month": 0, "day": "first_monday"})
    reviews = _events("review")
    order = demorecorderstory.ORDER_MONTH
    assert [each["at"]["month"] for each in reviews] == list(range(order + 1, 1))
    assert all(each["at"]["day"] == "first_monday" for each in reviews)
    assert all(each["name"] == "Revue de {mois}" for each in reviews)
    # The offer lasts twelve to fifteen months, and the project is half way through.
    assert 12 <= order - document["created"]["month"] <= 15
    assert 0.4 <= -order / (demorecorder.fifth_offer().schedule()["recette"][1] / 21.7) <= 0.6


def test_the_dates_stay_in_the_years_of_the_grid_of_the_rates() -> None:
    document = _document()
    whens = [document["created"], document["planning_start"]]
    whens += [each["at"] for each in document["events"]]
    for anchor in ANCHORS:
        assert {_day(anchor, each).year for each in whens} <= set(demoreference.YEARS), anchor
        # The tasks of the firm tranche too: the last one finishes before the grid ends. The
        # optional tranches go past it, as an offer does: inflation prices the years after.
        last = max(
            finish
            for plan in _story().plans.values()
            for _, finish in demorecorder.firm(plan).schedule().values()
        )
        finish = _start(anchor) + timedelta(days=round(last * 7 / 5) + 7)
        assert finish.year <= demoreference.YEARS[-1], (anchor, finish)


def test_the_file_names_what_the_reference_holds() -> None:
    document = _document()
    accounts = json.loads(demodata.files()["accounts.json"])["value"]["accounts"]
    emails = {each["email"] for each in accounts}
    assert {each["email"] for each in document["contributors"]} <= emails
    assert document["project"]["activity"] == "DA"
    roles = {code for code, *_ in demoreference.ROLES}
    categories = {code for code, *_ in demoreference.CATEGORIES}
    subprojects = {each["key"] for each in document["subprojects"]}
    packages = {each["key"] for each in document["work_packages"]}
    items = {item["key"] for each in document["work_packages"] for item in each["order_items"]}
    timelines = {each["key"] for each in document["timelines"]}
    declared = {
        task["key"]: task
        for event in document["events"]
        for change in event.get("risks", ())
        if change["op"] == "declare"
        for task in change["tasks"]
    }
    for tasks in (*_replayed(), declared):
        for key, task in tasks.items():
            if tasks is not declared:
                assert {link["after"] for link in task.get("links", ())} <= set(tasks), key
            assert task.get("work_package") in (None, *packages), key
            assert task.get("order_item") in (None, *items), key
            inscribed = {each.get("timeline") for each in task.get("inscriptions", ())}
            assert inscribed <= {None, *timelines}, key
            for line in task.get("lines", ()):
                assert ("role" in line) != ("category" in line), key
                assert line.get("role") in (None, *roles), key
                assert line.get("category") in (None, *categories), key
                assert line.get("subproject") in (None, *subprojects), key


# --- The risks ----------------------------------------------------------------------------------


def _coverage() -> list[tuple[str, float, int]]:
    """Give, after each event, what is left to cover as a share of the firm budget, and how many."""
    budget = WRITER.budget(demorecorder.firm(demorecorder.fifth_offer()))
    severity: dict[str, float] = {}
    probability: dict[str, float] = {}
    found: list[tuple[str, float, int]] = []
    for event in _document()["events"]:
        for change in event.get("risks", ()):
            if change["op"] == "declare":
                severity[change["key"]] = sum(
                    float(line["hours"]) * WRITER.rate(line["role"])
                    for task in change["tasks"]
                    for line in task["lines"]
                )
                probability[change["key"]] = float(change["probability"])
            elif change["op"] == "occur" or change["state"] == "dismissed":
                del probability[change["key"]]
            else:
                probability[change["key"]] = float(change["probability"])
        covered = sum(severity[key] * each for key, each in probability.items()) / budget
        found.append((event["type"], covered, len(probability)))
    return found


def test_the_risks_are_covered_as_the_affair_goes() -> None:
    coverage = _coverage()
    at_order = next(each for each in coverage if each[0] == "order")
    assert 0.13 <= at_order[1] <= 0.17
    assert 10 <= coverage[0][2] <= 13, "a dozen risks at the first offer"
    reviews = [covered for kind, covered, _ in coverage if kind == "review"]
    # Preliminary design, from the SRR to the PDR: about 20 %, with the risks it discovers.
    assert all(0.18 <= each <= 0.22 for each in reviews[5:11]), reviews[5:11]
    # Detailed design, to the second fire test: about 10 %.
    assert all(0.085 <= each <= 0.12 for each in reviews[13:24]), reviews[13:24]
    # The CDR pronounced: the cover goes on down, towards the 5 % of the end of the integration.
    assert 0.05 <= reviews[-1] < 0.07


def test_risks_are_discovered_and_dismissed_in_preliminary_design_and_two_occur() -> None:
    reviews = _events("review")
    preliminary = [change for each in reviews[:12] for change in each["risks"]]
    assert sum(1 for each in preliminary if each["op"] == "declare") >= 4
    assert sum(1 for each in preliminary if each.get("state") == "dismissed") >= 4
    occurred = {
        rank: change["key"]
        for rank, each in enumerate(reviews, start=1)
        for change in each["risks"]
        if change["op"] == "occur"
    }
    assert occurred == {15: "obso", demorecorderstory.FAILURE_MONTH: "feu"}


# --- The story ----------------------------------------------------------------------------------


def test_the_fire_test_is_over_when_the_review_says_it_failed() -> None:
    failure = demorecorderstory.FAILURE_MONTH
    _over_between("caps-ess-feu", failure)
    _over_between("caps-ess-dep", failure)
    said = _events("review")[failure - 1]
    assert "L'essai de tenue au feu de la maquette échoue" in said["description"]
    added = {change["task"]["key"] for change in said["changes"] if change["op"] == "add"}
    assert {"rep-feu-fab", "rep-feu-essai", "rep-feu-dep", "st-q-feu2", "cmd-isol"} <= added
    # The work the failure asks for starts after its review, not before.
    plan = _story().plans[failure]
    for anchor in ANCHORS:
        for key in ("cmd-isol", "dec-dev"):
            assert plan.schedule()[key][0] > _worked(anchor, failure) + MARGIN, key


def test_the_failure_shows_in_the_schedule_and_in_the_budget() -> None:
    failure = demorecorderstory.FAILURE_MONTH
    before, after = _story().plans[failure - 1], _story().plans[failure]
    slip = after.schedule()["cdr"][1] - before.schedule()["cdr"][1]
    assert 3 * 20 <= slip <= 5 * 22, slip
    assert after.schedule()["recette"][1] - before.schedule()["recette"][1] == slip
    more = WRITER.budget(after) - WRITER.budget(before)
    assert 0.05 <= more / WRITER.budget(demorecorder.firm(before)) <= 0.10


def test_the_second_fire_test_and_the_reviews_of_the_cycle_fall_where_the_reviews_say() -> None:
    second = demorecorderstory.SECOND_TEST_MONTH
    _over_between("rep-feu-dep", second)
    assert (
        "Le nouvel essai de tenue au feu est réussi" in _events("review")[second - 1]["description"]
    )
    for key, month in (("srr", 6), ("pdr", 12), ("cdr", 26)):
        _over_between(key, month)
        assert f"{key.upper()} prononcée" in _events("review")[month - 1]["description"]


def test_two_amendments_follow_their_review_and_a_revision_is_left_open() -> None:
    events = _document()["events"]
    amendments = _events("amendment")
    assert [each["label"] for each in amendments] == ["Avenant n°1", "Avenant n°2"]
    for each in amendments:
        before = events[events.index(each) - 1]
        assert before["type"] == "review"
        assert before["at"]["month"] == each["at"]["month"]
        assert any(change["op"] == "add" for change in each["changes"])
    assert events[-1]["type"] == "draft"
    assert events[-1]["changes"]
