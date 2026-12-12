# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""Tests of the witness project said once, and of the hours of work of its calendars."""

import json
import re
from datetime import UTC, date, datetime
from decimal import Decimal
from itertools import pairwise
from typing import Any, cast

import pytest

from wftools import mockdating, mockids, mockwitness
from wftools.mockcalendar import (
    ORIGIN,
    START_TO_START,
    Calendar,
    Instant,
    Predecessor,
    applicable,
    follow,
    to_hours,
)
from wftools.mockcorrelations import correlation
from wftools.mockids import PREFIX


def hours(*values: int) -> tuple[Decimal, ...]:
    return tuple(Decimal(value) for value in values)


STANDARD = Calendar("standard", hours(8, 8, 8, 8, 8, 0, 0))
FOUR_DAYS = Calendar("four", hours(10, 10, 10, 10, 0, 0, 0))


def at(day: int, worked: int | str = 0) -> Instant:
    """Return an instant of June 2026."""
    return Instant(date(2026, 6, day), Decimal(worked))


def test_today_is_the_instant_every_first_example_describes() -> None:
    assert datetime(2026, 6, 3, 14, 5, tzinfo=UTC) == mockwitness.TODAY
    instants = [event.instant for event in mockwitness.CHRONOLOGY]
    assert all(earlier < later for earlier, later in pairwise(instants))
    assert instants[0].date() == date(2025, 9, 1)
    assert mockwitness.TODAY.date() == instants[-1].date()
    assert instants[-1] <= mockwitness.TODAY
    # The project is created before its offer is opened (#287, C11).
    assert mockwitness.CREATED.on < mockwitness.OFFER_OPENED.on < mockwitness.OFFER_MARKED.on


def test_the_families_of_identifiers_lie_on_disjoint_ranges() -> None:
    generated = sorted(family.generated for family in mockids.IDENTIFIERS if family.generated)
    assert generated == list(range(1, 18))
    tails = {f"{n:012d}" for n in range(1_000)} | {f"{n:012x}" for n in range(0x1000)}
    for tail in sorted(tails):
        held = [family.what for family in mockids.IDENTIFIERS if family.holds(PREFIX + tail)]
        assert len(held) <= 1, (tail, held)
    # A number of the other writing is not of a family, and says so without failing.
    assert not any(family.holds(f"{PREFIX}00000000052a") for family in mockids.IDENTIFIERS)


def test_an_identifier_belongs_to_one_family() -> None:
    node = mockids.universe(521)
    assert node == "01926f3a-7c00-7000-8000-000000000521"
    assert [family.what for family in mockids.IDENTIFIERS if family.holds(node)] == [
        "nœuds de la structure"
    ]
    drawn = mockids.identifier(mockids.NODES, 4)
    assert drawn == "01926f3a-7c00-7000-8000-000100000004"
    assert [family.what for family in mockids.IDENTIFIERS if family.holds(drawn)] == [
        "nœuds engendrés"
    ]
    assert not any(family.holds("an identifier") for family in mockids.IDENTIFIERS)


def _core(task: mockwitness.Task) -> list[mockwitness.Task | mockwitness.Line]:
    return [task, *task.lines, *(each for child in task.children for each in _core(child))]


def test_the_core_has_one_identifier_a_node_and_its_lineage_apart() -> None:
    numbers = [each.number for root in mockwitness.CORE for each in _core(root)]
    assert len(numbers) == len(set(numbers)) == 24
    nodes = next(family for family in mockids.IDENTIFIERS if family.what.startswith("nœuds de"))
    lineages = next(family for family in mockids.IDENTIFIERS if family.first == 600)
    assert all(nodes.holds(mockids.universe(number)) for number in numbers)
    assert all(lineages.holds(mockids.universe(number + 100)) for number in numbers)


def test_the_witness_employs_three_active_roles_on_two_calendars() -> None:
    roles = {
        role["resource_role_id"]: role for role in mockwitness.fixture("resource_roles")["items"]
    }
    fitter = roles[mockwitness.CABLE_FITTER]
    assert (fitter["label"], fitter["is_active"]) == ("Monteur câbleur", True)
    assert fitter["cost_category_id"] == mockwitness.ELECTRICAL_ENGINEERING
    calendars = mockwitness.role_calendars()
    assert {role: calendar.calendar_id for role, calendar in calendars.items()} == {
        mockwitness.ENGINEER: mockwitness.STANDARD_WEEK,
        mockwitness.COMMISSIONING_TECHNICIAN: mockwitness.STANDARD_WEEK,
        mockwitness.CABLE_FITTER: mockwitness.FOUR_DAY_WEEK,
    }
    assert calendars[mockwitness.CABLE_FITTER].week == FOUR_DAYS.week
    assert mockwitness.default_calendar().week == STANDARD.week


@pytest.mark.parametrize(
    ("instant", "count"),
    [
        (Instant(ORIGIN), 0),
        (at(1), 8 * 5 * 21),
        (at(1, 3), 8 * 5 * 21 + 3),
        # Hours past those of the day count as its end; a Saturday, as the Friday before it.
        (at(1, 12), 8 * 5 * 21 + 8),
        (at(6, 4), 8 * 5 * 22),
        (Instant(date(2026, 1, 2), Decimal(8)), 0),
    ],
)
def test_an_instant_counts_its_hours_of_work_from_a_monday(instant: Instant, count: int) -> None:
    assert STANDARD.elapsed(instant) == count


def test_a_count_on_a_day_boundary_is_a_finish_or_a_start() -> None:
    friday_end = STANDARD.elapsed(at(5, 8))
    assert STANDARD.instant(friday_end, finish=True) == at(5, 8)
    assert STANDARD.instant(friday_end, finish=False) == at(8)
    # Before the Monday hours are counted from, a count falls in its own week.
    assert STANDARD.instant(Decimal(-16), finish=False) == Instant(date(2026, 1, 1))
    assert STANDARD.instant(Decimal(-8), finish=True) == Instant(date(2026, 1, 1), Decimal(8))


def test_a_duration_is_placed_hour_after_hour_on_its_calendar() -> None:
    # Five days of eight hours: a week of the standard calendar, four days of ten hours.
    forty = Decimal(40)
    assert STANDARD.finish_after(at(1), forty) == at(5, 8)
    assert FOUR_DAYS.finish_after(at(1), forty) == at(4, 10)
    assert FOUR_DAYS.finish_after(at(4, 6), Decimal(8)) == at(8, 4)
    assert FOUR_DAYS.start_at(at(5)) == at(8)
    assert FOUR_DAYS.start_before(at(8, 4), Decimal(8)) == at(4, 6)
    assert FOUR_DAYS.work_between(at(4, 6), at(8, 4)) == 8


def test_the_calendar_of_a_task_grants_each_day_the_fewest_hours_of_its_roles() -> None:
    # WF-PLA-0010: the standard week and the week of four days of ten hours leave four days of
    # eight hours; one calendar is itself, none the default.
    both = applicable([STANDARD, FOUR_DAYS, STANDARD], STANDARD)
    assert both.week == hours(8, 8, 8, 8, 0, 0, 0)
    assert applicable([FOUR_DAYS, FOUR_DAYS], STANDARD) is FOUR_DAYS
    assert applicable([], STANDARD) is STANDARD


def test_a_duration_or_a_lag_of_work_is_converted_into_hours() -> None:
    # WF-PLA-0160: by the installation's constants, 8 hours a day, 40 a week, 20 days a month.
    assert to_hours(2, "d") == 16
    assert to_hours(-2, "d") == -16
    assert to_hours(1, "w") == 40
    assert to_hours(1, "mo") == 160
    assert to_hours(30, "min") == Decimal("0.5")
    assert to_hours(3, "min") == Decimal("0.05")
    with pytest.raises(ValueError, match="ed is not a unit of work"):
        to_hours(1, "ed")


@pytest.mark.parametrize("minutes", [1, 2, 31])
def test_minutes_that_make_no_exact_hour_are_refused_rather_than_rounded(minutes: int) -> None:
    # WF-DAT-0100 counts exact hours: a minute is 0.01666… of an hour, which no decimal holds.
    with pytest.raises(ValueError, match=f"{minutes} minutes make no exact decimal of an hour"):
        to_hours(minutes, "min")


@pytest.mark.parametrize("link_type", ["finish_to_finish", "start_to_finish"])
def test_a_link_that_does_not_count_from_a_finish_to_a_start_or_from_starts_is_refused(
    link_type: str,
) -> None:
    friday = Predecessor(at(1), at(5, 8), link_type)
    with pytest.raises(ValueError, match=f"the link {link_type} is not placed here"):
        follow(STANDARD, [friday], Decimal(8), at(1))


def test_a_milestone_reads_the_end_of_a_day_only_when_a_finish_to_start_link_drives_it() -> None:
    # Started with its start-to-start predecessor, without lag, a milestone sits at its first
    # hour, the Monday, not the Friday before; without a predecessor, at the first hour of the
    # origin (WF-PLA-0050).
    monday = Predecessor(at(8), at(12, 8), START_TO_START)
    assert follow(STANDARD, [monday], Decimal(0), at(1)) == (at(8), at(8))
    assert follow(STANDARD, [], Decimal(0), at(8)) == (at(8), at(8))
    # Both drive it to the same count: the finish-to-start link reads it as a finish.
    friday = Predecessor(at(1), at(5, 8))
    assert follow(STANDARD, [monday, friday], Decimal(0), at(1)) == (at(5, 8), at(5, 8))


@pytest.mark.parametrize("start", [at(1), at(4, 10), at(5, 8), at(6), at(8, 3)])
@pytest.mark.parametrize("worked", ["0", "0.5", "8", "10", "40"])
def test_a_task_never_finishes_before_it_starts(start: Instant, worked: str) -> None:
    for calendar in (STANDARD, FOUR_DAYS):
        duration = Decimal(worked)
        assert calendar.elapsed(calendar.finish_after(start, duration)) >= calendar.elapsed(start)
        assert calendar.elapsed(calendar.start_before(start, duration)) <= calendar.elapsed(start)


def test_a_milestone_sits_where_its_predecessor_finishes() -> None:
    # A task finished on the Friday at 8 hours: a milestone it leads to starts and finishes
    # there, not on the Monday after (WF-PLA-0050); a task, on the Monday at the first hour.
    friday = Predecessor(at(1), at(5, 8))
    assert follow(STANDARD, [friday], Decimal(0), at(1)) == (at(5, 8), at(5, 8))
    assert follow(STANDARD, [friday], Decimal(8), at(1)) == (at(8), at(8, 8))
    # Backwards on a day boundary, a start is the first hour of the next working day.
    assert STANDARD.start_before(at(8, 8), Decimal(8)) == at(8)
    assert FOUR_DAYS.start_before(at(4, 10), Decimal(40)) == at(1)


def test_a_start_to_start_lag_is_placed_on_the_successor_calendar() -> None:
    # A week of lag is forty hours: on the week of four days of ten hours, from Monday to
    # Thursday, so that the successor starts the next Monday (WF-PLA-0010).
    monday = Predecessor(at(1), at(5, 8), START_TO_START, to_hours(1, "w"))
    start, finish = follow(FOUR_DAYS, [monday], to_hours(1, "d"), at(1))
    assert (start, finish) == (at(8), at(8, 8))
    assert FOUR_DAYS.work_between(at(1), start) == 40


def test_a_calendar_skips_the_days_it_does_not_work() -> None:
    from_tuesday = Calendar("from-tuesday", hours(0, 8, 8, 8, 8, 0, 0))
    assert from_tuesday.instant(Decimal(0), finish=False) == Instant(date(2026, 1, 6))
    assert from_tuesday.instant(Decimal(8), finish=True) == Instant(date(2026, 1, 6), Decimal(8))
    assert from_tuesday.instant(Decimal(32), finish=False) == Instant(date(2026, 1, 13))


def test_a_calendar_without_any_hour_cannot_date_a_task() -> None:
    weekend = Calendar("weekend", hours(0, 0, 0, 0, 0, 8, 8))
    none = applicable([STANDARD, weekend], STANDARD)
    with pytest.raises(ValueError, match="standard∩weekend grants no hour"):
        none.finish_after(at(1), Decimal(8))


def _dates() -> dict[int, tuple[Instant, Instant]]:
    """Date the tasks of the core from their links alone, by number of task."""
    return {number: (each.start, each.finish) for number, each in mockdating.schedule().items()}


def _on(month: int, day: int, worked: int = 0) -> Instant:
    return Instant(date(2026, month, day), Decimal(worked))


def test_the_core_is_dated_by_its_links() -> None:
    dates = _dates()
    assert dates[522] == (_on(3, 2), _on(4, 10, 8))
    assert dates[524] == (_on(4, 13), _on(4, 24, 8))
    assert dates[525] == (_on(4, 24, 8), _on(4, 24, 8))
    # Two days of lead from the finish of the detailed studies, on the Friday at 8 hours.
    assert dates[526] == (_on(4, 9), _on(4, 15, 8))
    # A week after the reception of the studies; the factory acceptance at the end of the wiring.
    assert dates[552] == (_on(5, 4), _on(6, 30, 8))
    assert dates[542] == (_on(5, 4), _on(5, 8, 8))
    assert dates[544] == (_on(5, 11), _on(5, 15, 8))
    assert dates[556] == (_on(6, 30, 8), _on(6, 30, 8))


def test_the_figures_of_the_core_are_those_of_the_other_examples() -> None:
    risks = {risk["risk_id"]: risk for risk in mockwitness.fixture("risks")["items"]}
    delay, rework = risks[mockids.universe(752)], risks[mockids.universe(751)]
    lines = {
        line.number: line
        for root in mockwitness.CORE
        for task in _core(root)
        if isinstance(task, mockwitness.Task)
        for line in task.lines
    }
    # The lines merged by the occurrence of 752 are budgeted nothing — the occurrence does not
    # move the reference (WF-RIS-0060) —, and reestimated at their own estimate, 200 in all;
    # the occurrence merged into the current revision, opened on 2 February, before the studies.
    merged = [lines[543], lines[545]]
    assert [line.budgeted for line in merged] == [Decimal(0), Decimal(0)]
    assert sum(line.unit or 0 for line in merged) == Decimal(delay["severity"])
    assert mockwitness.RISK_751_REVIEWED.on < mockwitness.RISK_752_OCCURRED.on
    assert mockwitness.RISK_752_OCCURRED.on < mockwitness.STUDIES_STARTED.on
    # The provision of 751, its severity at its probability; the wiring at the rate of 2026.
    assert lines[555].unit == Decimal(rework["severity"]) * Decimal(rework["probability"])
    rates = mockwitness.fixture("volume/hourly_rates")
    [rate] = [entry for entry in rates if entry["year"] == 2026]
    assert (lines[553].hours or 0) * Decimal(rate["amount"]) == Decimal("1000.00")


_STRUCTURE = (
    "nœuds de la structure",
    "nœuds engendrés",
    "nœuds de l'avenant 2, celui du nœud 5nn de la principale en 12nn",
    "nœuds engendrés de l'avenant 2",
    "nœuds du devis propre du risque 751, le nœud 5nn de la principale en 20nn",
    "nœuds du devis propre du risque 752 dans la référence, le nœud 5nn en 30nn",
    "nœuds engendrés du devis propre du risque 751",
)
_LINEAGES = ("lignées, celle du nœud 5nn en 6nn", "lignées engendrées", "jalons du portefeuille")
_KEYS = {
    "node_id": _STRUCTURE,
    "node_ids": _STRUCTURE,
    "subordinate_node_ids": _STRUCTURE,
    "after_node_id": _STRUCTURE,
    "predecessor_node_id": _STRUCTURE,
    "successor_node_id": _STRUCTURE,
    "manual_node_id": _STRUCTURE,
    "provision_node_id": _STRUCTURE,
    "parent_id": (*_STRUCTURE, "nœuds d'organisation"),
    # The lineage of a differential is its structure at its creation (US-4250, #5976).
    "lineage_id": (*_LINEAGES, "structures"),
    "parent_lineage_id": _LINEAGES,
    "provision_lineage_id": _LINEAGES,
    "provision_task_lineage_id": _LINEAGES,
    "copy_lineage_id": _LINEAGES,
    "removed_lineage_ids": _LINEAGES,
    "predecessor_lineage_id": _LINEAGES,
    "task_lineage_id": _LINEAGES,
    "project_id": ("projets", "projets du portefeuille"),
    "revision_id": ("révisions",),
    "source_revision_id": ("révisions",),
    "created_revision_id": ("révisions",),
    "ended_revision_id": ("révisions",),
    "current_revision_id": ("révisions",),
    "reference_revision_id": ("révisions",),
    "from_revision_id": ("révisions",),
    "to_revision_id": ("révisions",),
    "structure_id": ("structures",),
    "user_id": ("comptes",),
    "cost_category_id": ("catégories de coût", "catégories de la grille des taux"),
    "cost_category_ids": ("catégories de coût",),
    "resource_role_id": ("rôles de ressources",),
    "cost_type_id": ("natures de coût",),
    "org_node_id": ("nœuds d'organisation",),
    "calendar_id": ("calendriers",),
    "activity_id": ("activités",),
    "access_role_id": ("rôles d'habilitation",),
    "access_role_ids": ("rôles d'habilitation",),
    "resource_role_ids": ("rôles de ressources",),
    "risk_id": ("risques", "risques du portefeuille"),
    "origin_risk_id": ("risques",),
    "subproject_id": ("sous-projets",),
    "provision_cost_category_id": ("catégories de coût",),
    "provision_subproject_id": ("sous-projets",),
    "order_item_id": ("lots, postes et livrables du lotissement",),
    "task_node_id": _STRUCTURE,
    "work_package_id": ("lots, postes et livrables du lotissement",),
    "deliverable_id": ("lots, postes et livrables du lotissement",),
    "scope": ("sous-projets",),
    "key": (
        "natures de coût",
        "sous-projets",
        "lots, postes et livrables du lotissement",
        "nœuds d'organisation",
    ),
    "backup_id": ("sauvegardes",),
    "task_id": ("tâches de fond", "tâches de fond, suite"),
    "paste_id": ("collages", "collages, suite"),
    "correlation_id": (
        "corrélations",
        "corrélations, suite",
        "corrélations, seconde suite",
        "corrélations, troisième suite",
        "corrélations engendrées",
    ),
    "conflicting_object_id": (
        "nœuds d'organisation",
        "rôles de ressources",
        "natures de coût",
        "catégories de coût",
        "projets",
        "révisions",
        "sous-projets",
        "calendriers",
        *_STRUCTURE,
        "comptes",
        "activités",
    ),
    "audit_event_id": ("inscriptions du journal d'audit",),
    "object_id": (
        "projets",
        "révisions",
        "structures",
        "comptes",
        "rôles d'habilitation",
        "risques",
        "sauvegardes",
        "imports et téléversements",
        "lignes de coût réel",
    ),
    "upload_id": ("imports et téléversements",),
    "chunked_upload_id": ("imports et téléversements",),
    "import_id": ("imports et téléversements",),
    "timeline_id": ("chronologies",),
    "cost_line_id": ("lignes de coût réel", "lignes de coût réel engendrées"),
    "cost_import_id": ("imports de coûts réels",),
    "created_by_cost_import_id": ("imports de coûts réels",),
    "updated_by_cost_import_ids": ("imports de coûts réels",),
}
"""The families an identifier may be of, by the key that carries it."""

_TRESPASSES: set[tuple[str, str]] = set()
"""The identifiers written by hand off the range of their family (#287, C16): none left, since
EP-02/L25 moved the background tasks, the pastes and the correlations onto their ranges."""


def _identifiers(value: Any, key: str = "") -> list[tuple[str, str]]:
    """Return each identifier of a value read from JSON, with the key that carries it."""
    if isinstance(value, str):
        return [(key, value)] if value.startswith(PREFIX) else []
    if isinstance(value, list):
        items = cast("list[Any]", value)
        return [found for item in items for found in _identifiers(item, key)]
    if isinstance(value, dict):
        fields = cast("dict[str, Any]", value)
        return [found for name, item in fields.items() for found in _identifiers(item, name)]
    return []


def test_each_identifier_of_the_examples_is_of_the_family_its_key_names() -> None:
    families = {family.what: family for family in mockids.IDENTIFIERS}
    trespasses: set[tuple[str, str]] = set()
    for path in sorted(mockwitness.FIXTURES.rglob("*.json")):
        example = json.loads(path.read_text(encoding="utf-8"))
        # The correlation of a new example of an error (its value an envelope, with a `status`) is
        # derived from its name, off every range (#1007): tests/test_mockcorrelations.py holds
        # it, not a family.
        derived = correlation(path.relative_to(mockwitness.FIXTURES).with_suffix("").as_posix())
        for key, value in _identifiers(example["value"]):
            assert key in _KEYS, f"{path.name}: {key} names no family"
            if (key, value) == ("correlation_id", derived) and "status" in example["value"]:
                continue
            if not any(families[name].holds(value) for name in _KEYS[key]):
                trespasses.add((key, value.removeprefix(PREFIX)))
    assert trespasses == _TRESPASSES


_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")

_FOREIGN = frozenset({"subject"})
"""The keys whose identifiers are not the server's: the subject of an account at the identity
provider, which draws it."""


def _uuids(value: Any, key: str = "") -> list[tuple[str, str]]:
    """Return each UUID a value read from JSON carries, with the key that carries it."""
    if isinstance(value, str):
        return [(key, found) for found in _UUID.findall(value)]
    if isinstance(value, list):
        items = cast("list[Any]", value)
        return [found for item in items for found in _uuids(item, key)]
    if isinstance(value, dict):
        fields = cast("dict[str, Any]", value)
        return [found for name, item in fields.items() for found in _uuids(item, name)]
    return []


def test_every_identifier_of_the_examples_carries_the_prefix_of_the_universe() -> None:
    strays = [
        (path.name, key, value)
        for path in sorted(mockwitness.FIXTURES.rglob("*.json"))
        for key, value in _uuids(json.loads(path.read_text(encoding="utf-8"))["value"])
        if key not in _FOREIGN and not value.startswith(PREFIX)
    ]
    assert strays == []


def _problems(value: Any) -> list[dict[str, Any]]:
    """Return each `problem` a value read from JSON nests: the failure of a task, of a backup."""
    if isinstance(value, list):
        items = cast("list[Any]", value)
        return [found for item in items for found in _problems(item)]
    if not isinstance(value, dict):
        return []
    fields = cast("dict[str, Any]", value)
    nested = fields.get("problem")
    own = [cast("dict[str, Any]", nested)] if isinstance(nested, dict) else []
    return own + [found for item in fields.values() for found in _problems(item)]


def test_the_failure_of_a_task_carries_the_correlation_of_the_task() -> None:
    # `BackgroundTaskRef.problem`, `OperationOutcome.problem` (WF-OBS-0020).
    found = {
        path.name: problem
        for path in sorted(mockwitness.FIXTURES.rglob("*.json"))
        for problem in _problems(json.loads(path.read_text(encoding="utf-8"))["value"])
    }
    assert "task_failed.json" in found
    assert [name for name, problem in found.items() if "correlation_id" not in problem] == []
